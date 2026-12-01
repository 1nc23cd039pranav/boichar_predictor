"""mat_hdf5_reader.py - Pure-Python HDF5 v0 reader for MATLAB v7.3 (.mat) hyperspectral cubes.

Reads zlib-compressed chunked numeric datasets (such as Agro-HSR `Test_N.mat` cubes)
using only stdlib (`struct`, `zlib`) + `numpy` when native C-extension HDF5 readers
(`h5py`, `pyfive`) are blocked by host DLL policies.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import Tuple

import numpy as np


def _cstr(buf: bytes, offset: int) -> str:
    end = buf.index(b"\x00", offset)
    return buf[offset:end].decode("utf-8", "replace")


def _parse_ohdr_msgs(buf: bytes, ohdr_off: int, base: int) -> list[tuple[int, bytes]]:
    ver, _, n_msgs, _, hdr_size, _ = struct.unpack_from("<BBHIII", buf, ohdr_off)
    if ver != 1:
        raise ValueError(f"Unsupported HDF5 OHDR version {ver}")
    msgs: list[tuple[int, bytes]] = []
    pos = ohdr_off + 16
    end = pos + hdr_size
    while pos < end and pos + 8 <= len(buf):
        m_type, m_size, _m_flags = struct.unpack_from("<HHB", buf, pos)
        payload = buf[pos + 8 : pos + 8 + m_size]
        msgs.append((m_type, payload))
        if m_type == 0x0010:  # Object Header Continuation
            cont_addr, _cont_len = struct.unpack_from("<QQ", payload, 0)
            pos = base + cont_addr
            continue
        pos += 8 + ((m_size + 7) // 8) * 8
    return msgs


def read_mat_cube_pure(mat_path: Path, dataset_name: str = "cube") -> np.ndarray:
    """Read a numeric dataset from a MATLAB v7.3 HDF5 (.mat) file."""
    try:
        import h5py
        with h5py.File(mat_path, "r") as handle:
            return np.asarray(handle[dataset_name], dtype=np.float32)
    except Exception:
        pass

    b = mat_path.read_bytes()
    sig = b"\x89HDF\r\n\x1a\n"
    base = b.find(sig)
    if base < 0:
        raise ValueError(f"Not an HDF5 MATLAB v7.3 file: {mat_path}")

    # Root symbol table entry is at base + 56 in HDF5 Superblock v0
    btree_addr, heap_addr = struct.unpack_from("<QQ", b, base + 56 + 24)
    heap_data_addr = struct.unpack_from("<Q", b, base + heap_addr + 24)[0]

    # Walk root group's B-tree v1 (type 0) -> SNOD nodes
    target_ohdr: int | None = None
    stack = [btree_addr]
    seen_bt = set()
    while stack and target_ohdr is None:
        addr = stack.pop()
        if addr in seen_bt:
            continue
        seen_bt.add(addr)
        pos = base + addr
        _sig, _ntype, lvl, nent, _left, _right = struct.unpack_from("<4sBBHQQ", b, pos)
        epos = pos + 24
        for _ in range(nent):
            _key0, child_addr = struct.unpack_from("<QQ", b, epos)
            epos += 16
            if lvl > 0:
                stack.append(child_addr)
            else:
                spos = base + child_addr
                if b[spos : spos + 4] == b"SNOD":
                    _, _ver, _, nsym = struct.unpack_from("<4sBBH", b, spos)
                    sp = spos + 8
                    for _s in range(nsym):
                        noff, ohdr, _ctype, _ = struct.unpack_from("<QQII", b, sp)
                        sp += 40
                        name = _cstr(b, base + heap_data_addr + noff)
                        if name == dataset_name:
                            target_ohdr = ohdr
                            break

    if target_ohdr is None:
        raise KeyError(f"Dataset '{dataset_name}' not found in {mat_path}")

    msgs = _parse_ohdr_msgs(b, base + target_ohdr, base)
    dims: Tuple[int, ...] = ()
    dtype_cls = 1
    dtype_size = 8
    layout_cls = None
    layout_payload = b""
    has_deflate = False

    for m_type, payload in msgs:
        if m_type == 0x0001:  # Dataspace
            _ver, ndim, _flags = struct.unpack_from("<BBB", payload, 0)
            dims = struct.unpack_from(f"<{ndim}Q", payload, 8)
        elif m_type == 0x0003:  # Datatype
            cb, _b0, _b1, _b2, dtype_size = struct.unpack_from("<BBBBI", payload, 0)
            dtype_cls = cb & 0x0F
        elif m_type == 0x0008:  # Data Layout
            _lver, layout_cls = struct.unpack_from("<BB", payload, 0)
            layout_payload = payload
        elif m_type == 0x000B:  # Filter Pipeline
            if b"deflate" in payload or (len(payload) >= 12 and struct.unpack_from("<H", payload, 8)[0] == 1):
                has_deflate = True

    if dtype_cls == 1 and dtype_size == 8:
        np_dtype = np.dtype("<f8")
    elif dtype_cls == 1 and dtype_size == 4:
        np_dtype = np.dtype("<f4")
    elif dtype_cls == 0 and dtype_size == 2:
        np_dtype = np.dtype("<u2")
    else:
        raise ValueError(f"Unsupported HDF5 datatype cls={dtype_cls}, size={dtype_size}")

    if layout_cls == 1:  # Contiguous
        addr, size_bytes = struct.unpack_from("<QQ", layout_payload, 2)
        arr = np.frombuffer(b[base + addr : base + addr + size_bytes], dtype=np_dtype)
        return arr.reshape(dims).astype(np.float32)

    if layout_cls != 2:
        raise ValueError(f"Unsupported HDF5 layout class {layout_cls}")

    # Chunked layout (v3): ndim_stored(1) at offset 2, btree_addr(8) at offset 3, chunk_dims at offset 11
    ndim_stored = layout_payload[2]
    data_ndim = ndim_stored - 1
    chunk_btree = struct.unpack_from("<Q", layout_payload, 3)[0]
    chunk_dims = struct.unpack_from(f"<{data_ndim}I", layout_payload, 11)
    out = np.zeros(dims, dtype=np_dtype)

    # Walk B-tree v1 type 1 (raw data chunks)
    bt_stack = [chunk_btree]
    visited = set()
    entry_stride = 8 + (ndim_stored * 8) + 8  # chunk_size(4)+filter_mask(4)+coords((data_ndim+1)*8)+child(8)
    while bt_stack:
        addr = bt_stack.pop()
        if addr in visited:
            continue
        visited.add(addr)
        pos = base + addr
        sig, ntype, lvl, nent, _l, _r = struct.unpack_from("<4sBBHQQ", b, pos)
        if sig != b"TREE" or ntype != 1:
            raise ValueError(f"Unexpected chunk B-tree node sig={sig!r} type={ntype}")
        ep = pos + 24
        for _ in range(nent):
            chunk_nbytes, _fmask = struct.unpack_from("<II", b, ep)
            coords = struct.unpack_from(f"<{ndim_stored}Q", b, ep + 8)
            child_addr = struct.unpack_from("<Q", b, ep + 8 + ndim_stored * 8)[0]
            ep += entry_stride
            if lvl > 0:
                bt_stack.append(child_addr)
            else:
                raw_chunk = b[base + child_addr : base + child_addr + chunk_nbytes]
                if has_deflate:
                    raw_chunk = zlib.decompress(raw_chunk)
                chunk_arr = np.frombuffer(raw_chunk, dtype=np_dtype).reshape(chunk_dims)
                slices = tuple(
                    slice(int(c), min(int(c + cd), int(d)))
                    for c, cd, d in zip(coords[:data_ndim], chunk_dims, dims)
                )
                valid_shape = tuple(s.stop - s.start for s in slices)
                out[slices] = chunk_arr[tuple(slice(0, vs) for vs in valid_shape)]

    return out.astype(np.float32)
