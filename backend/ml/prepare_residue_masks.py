"""
prepare_residue_masks.py - Rasterize human-labeled polygon segmentation masks
from local CC BY 4.0 Roboflow datasets (`crop_residue` and `straw_rtpbz`) into
clean, SHA-1 deduplicated binary residue segmentation pairs under
`backend/data/residue_seg/{train,val,test}/{images,masks}`.

Positive residue classes:
  - crop_residue: 'crop-residue' (id 0), 'straw' (id 4)
  - straw_rtpbz : 'Straw' (id 0)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "residue_seg"

RESIDUE_LABELS = {"crop-residue", "straw"}


def _read_names(ds_dir: Path) -> list[str]:
    cfg = yaml.safe_load((ds_dir / "data.yaml").read_text(encoding="utf-8"))
    names = cfg["names"]
    return [names[i] for i in range(len(names))] if isinstance(names, dict) else list(names)


def _rasterize_polygons(label_path: Path, positive_ids: set[int], h: int, w: int) -> tuple[np.ndarray, bool]:
    mask = np.zeros((h, w), dtype=np.uint8)
    has_poly = False
    for raw_line in label_path.read_text(encoding="utf-8").splitlines():
        parts = raw_line.strip().split()
        if len(parts) < 7 or (len(parts) - 1) % 2 != 0:
            continue
        cls_id = int(float(parts[0]))
        if cls_id not in positive_ids:
            continue
        coords = [float(v) for v in parts[1:]]
        pts = np.array([[coords[i] * w, coords[i + 1] * h] for i in range(0, len(coords), 2)], dtype=np.int32)
        if len(pts) >= 3:
            cv2.fillPoly(mask, [pts], 255)
            has_poly = True
    return mask, has_poly


def prepare_dataset(
    max_straw_train: int = 360,
    max_straw_val: int = 100,
    max_straw_test: int = 200,
    img_size: int = 256,
    seed: int = 42,
) -> dict:
    import shutil
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    for sp in ("train", "val", "test"):
        (OUT_DIR / sp / "images").mkdir(parents=True, exist_ok=True)
        (OUT_DIR / sp / "masks").mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    seen_sha1: set[str] = set()
    counts = {"train": 0, "val": 0, "test": 0}

    sources = [
        ("crop_residue", ROOT / "data" / "roboflow" / "crop_residue", {"train": 100, "valid": 50, "test": 50}),
        ("straw_rtpbz", ROOT / "data" / "roboflow" / "straw_rtpbz", {"train": max_straw_train, "valid": max_straw_val, "test": max_straw_test}),
    ]

    for src_name, src_dir, limits in sources:
        if not (src_dir / "data.yaml").exists():
            continue
        names = _read_names(src_dir)
        pos_ids = {i for i, n in enumerate(names) if n.strip().lower() in RESIDUE_LABELS}
        for sp_src, sp_dst in (("train", "train"), ("valid", "val"), ("test", "test")):
            img_dir = src_dir / sp_src / "images"
            lbl_dir = src_dir / sp_src / "labels"
            if not img_dir.exists():
                continue
            candidates = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            if len(candidates) > limits[sp_src]:
                rng.shuffle(candidates)
                candidates = candidates[: limits[sp_src]]

            for img_p in candidates:
                raw = img_p.read_bytes()
                digest = hashlib.sha1(raw).hexdigest()
                if digest in seen_sha1:
                    continue
                lbl_p = lbl_dir / f"{img_p.stem}.txt"
                if not lbl_p.exists():
                    continue
                bgr = cv2.imread(str(img_p), cv2.IMREAD_COLOR)
                if bgr is None:
                    continue
                h, w = bgr.shape[:2]
                mask, has_poly = _rasterize_polygons(lbl_p, pos_ids, h, w)
                if not has_poly and src_name == "straw_rtpbz":
                    continue
                seen_sha1.add(digest)
                bgr_resized = cv2.resize(bgr, (img_size, img_size), interpolation=cv2.INTER_AREA)
                mask_resized = cv2.resize(mask, (img_size, img_size), interpolation=cv2.INTER_NEAREST)
                stem = f"{src_name}_{digest[:12]}"
                cv2.imwrite(str(OUT_DIR / sp_dst / "images" / f"{stem}.jpg"), bgr_resized, [cv2.IMWRITE_JPEG_QUALITY, 92])
                cv2.imwrite(str(OUT_DIR / sp_dst / "masks" / f"{stem}.png"), mask_resized)
                counts[sp_dst] += 1

    meta = {
        "sources": ["crop_residue (CC BY 4.0)", "straw_rtpbz (CC BY 4.0)"],
        "splits": counts,
        "image_size": img_size,
        "dedup": "sha1_unique_across_all_splits",
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-straw", type=int, default=360)
    parser.add_argument("--val-straw", type=int, default=100)
    parser.add_argument("--test-straw", type=int, default=200)
    args = parser.parse_args()
    print(json.dumps(prepare_dataset(args.train_straw, args.val_straw, args.test_straw), indent=2))
