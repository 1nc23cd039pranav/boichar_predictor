"""
prepare_residue_masks.py - Build a balanced, multi-crop pixel segmentation dataset from local
CC BY 4.0 Roboflow datasets:
  1. agriculture_waste (Wheat Straw, Paddy Straw, Corn Cobs, Rice Husk, SugarCane polygons + clean negatives)
  2. crop_residue (scattered field straw/stubble over soil/green vegetation/rock)
  3. straw_rtpbz (capped field straw bales/swaths so bales do not drown out loose residue)

Output: `backend/data/residue_seg/{train,val,test}/{images,masks}` (SHA-1 deduplicated across all splits).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "residue_seg"

# Positive classes by source dataset
CROP_RESIDUE_LABELS = {"crop-residue", "straw"}
STRAW_RTPBZ_LABELS = {"straw"}
AGRI_WASTE_RESIDUE_LABELS = {"wheat straw", "paddy straw", "corn cobs", "rice husk", "sugarcane"}


def _read_names(ds_dir: Path) -> list[str]:
    cfg = yaml.safe_load((ds_dir / "data.yaml").read_text(encoding="utf-8"))
    names = cfg["names"]
    return [names[i] for i in range(len(names))] if isinstance(names, dict) else list(names)


def _inspect_label(label_path: Path, positive_ids: set[int]) -> tuple[bool, int]:
    """Quickly check whether a YOLO-seg label file has positive residue polygons."""
    has_pos = False
    poly_count = 0
    for raw_line in label_path.read_text(encoding="utf-8").splitlines():
        parts = raw_line.strip().split()
        if len(parts) < 7 or (len(parts) - 1) % 2 != 0:
            continue
        poly_count += 1
        if int(float(parts[0])) in positive_ids:
            has_pos = True
    return has_pos, poly_count


def _rasterize_polygons(label_path: Path, positive_ids: set[int], h: int, w: int) -> tuple[np.ndarray, bool, int]:
    """Rasterize polygon annotations. Returns (binary_mask, has_positive_poly, total_poly_count)."""
    mask = np.zeros((h, w), dtype=np.uint8)
    has_pos = False
    poly_count = 0
    for raw_line in label_path.read_text(encoding="utf-8").splitlines():
        parts = raw_line.strip().split()
        if len(parts) < 7 or (len(parts) - 1) % 2 != 0:
            continue
        poly_count += 1
        cls_id = int(float(parts[0]))
        if cls_id not in positive_ids:
            continue
        coords = [float(v) for v in parts[1:]]
        pts = np.array([[coords[i] * w, coords[i + 1] * h] for i in range(0, len(coords), 2)], dtype=np.int32)
        if len(pts) >= 3:
            cv2.fillPoly(mask, [pts], 255)
            has_pos = True
    return mask, has_pos, poly_count


def _save_pair(
    src_name: str,
    digest: str,
    bgr: np.ndarray,
    mask: np.ndarray,
    sp_dst: str,
    img_size: int,
    repeat: int = 1,
) -> int:
    bgr_resized = cv2.resize(bgr, (img_size, img_size), interpolation=cv2.INTER_AREA)
    mask_resized = cv2.resize(mask, (img_size, img_size), interpolation=cv2.INTER_NEAREST)
    saved = 0
    for r in range(repeat):
        suffix = "" if r == 0 else f"_r{r}"
        stem = f"{src_name}_{digest[:12]}{suffix}"
        cv2.imwrite(str(OUT_DIR / sp_dst / "images" / f"{stem}.jpg"), bgr_resized, [cv2.IMWRITE_JPEG_QUALITY, 92])
        cv2.imwrite(str(OUT_DIR / sp_dst / "masks" / f"{stem}.png"), mask_resized)
        saved += 1
    return saved


def prepare_dataset(
    max_straw_train: int = 220,
    max_straw_val: int = 75,
    max_straw_test: int = 100,
    max_neg_train: int = 80,
    max_neg_val: int = 25,
    max_neg_test: int = 25,
    img_size: int = 256,
    seed: int = 42,
) -> dict:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    for sp in ("train", "val", "test"):
        (OUT_DIR / sp / "images").mkdir(parents=True, exist_ok=True)
        (OUT_DIR / sp / "masks").mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    seen_sha1: set[str] = set()
    counts = {"train": 0, "val": 0, "test": 0}
    per_source = {}

    # 1. Multi-crop residue polygons from agriculture_waste (+ sampled negative non-residue images)
    aw_dir = ROOT / "data" / "roboflow" / "agriculture_waste"
    if (aw_dir / "data.yaml").exists():
        names = _read_names(aw_dir)
        pos_ids = {i for i, n in enumerate(names) if n.strip().lower() in AGRI_WASTE_RESIDUE_LABELS}
        neg_limits = {"train": max_neg_train, "valid": max_neg_val, "test": max_neg_test}
        per_source["agriculture_waste_pos"] = {"train": 0, "val": 0, "test": 0}
        per_source["agriculture_waste_neg"] = {"train": 0, "val": 0, "test": 0}

        for sp_src, sp_dst in (("train", "train"), ("valid", "val"), ("test", "test")):
            img_dir = aw_dir / sp_src / "images"
            lbl_dir = aw_dir / sp_src / "labels"
            if not img_dir.exists():
                continue
            neg_candidates = []
            for img_p in sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}):
                lbl_p = lbl_dir / f"{img_p.stem}.txt"
                if not lbl_p.exists():
                    continue
                has_pos, poly_count = _inspect_label(lbl_p, pos_ids)
                if not has_pos:
                    if poly_count > 0:
                        neg_candidates.append(img_p)
                    continue
                raw = img_p.read_bytes()
                digest = hashlib.sha1(raw).hexdigest()
                if digest in seen_sha1:
                    continue
                bgr = cv2.imread(str(img_p), cv2.IMREAD_COLOR)
                if bgr is None:
                    continue
                h, w = bgr.shape[:2]
                mask, _, _ = _rasterize_polygons(lbl_p, pos_ids, h, w)
                seen_sha1.add(digest)
                n_saved = _save_pair("agri_waste", digest, bgr, mask, sp_dst, img_size)
                counts[sp_dst] += n_saved
                per_source["agriculture_waste_pos"][sp_dst] += n_saved

            rng.shuffle(neg_candidates)
            neg_saved = 0
            for img_p in neg_candidates:
                if neg_saved >= neg_limits[sp_src]:
                    break
                raw = img_p.read_bytes()
                digest = hashlib.sha1(raw).hexdigest()
                if digest in seen_sha1:
                    continue
                bgr = cv2.imread(str(img_p), cv2.IMREAD_COLOR)
                if bgr is None:
                    continue
                seen_sha1.add(digest)
                zmask = np.zeros(bgr.shape[:2], dtype=np.uint8)
                n_saved = _save_pair("agri_neg", digest, bgr, zmask, sp_dst, img_size)
                counts[sp_dst] += n_saved
                per_source["agriculture_waste_neg"][sp_dst] += n_saved
                neg_saved += n_saved

    # 2. Field residue images over soil/green vegetation (crop_residue)
    cr_dir = ROOT / "data" / "roboflow" / "crop_residue"
    if (cr_dir / "data.yaml").exists():
        names = _read_names(cr_dir)
        pos_ids = {i for i, n in enumerate(names) if n.strip().lower() in CROP_RESIDUE_LABELS}
        per_source["crop_residue"] = {"train": 0, "val": 0, "test": 0}
        for sp_src, sp_dst in (("train", "train"), ("valid", "val"), ("test", "test")):
            img_dir = cr_dir / sp_src / "images"
            lbl_dir = cr_dir / sp_src / "labels"
            if not img_dir.exists():
                continue
            for img_p in sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}):
                lbl_p = lbl_dir / f"{img_p.stem}.txt"
                if not lbl_p.exists():
                    continue
                raw = img_p.read_bytes()
                digest = hashlib.sha1(raw).hexdigest()
                if digest in seen_sha1:
                    continue
                bgr = cv2.imread(str(img_p), cv2.IMREAD_COLOR)
                if bgr is None:
                    continue
                h, w = bgr.shape[:2]
                mask, _, _ = _rasterize_polygons(lbl_p, pos_ids, h, w)
                seen_sha1.add(digest)
                # Slightly upweight rare scattered field shots in train only (no leakage to val/test)
                repeat = 3 if sp_dst == "train" else 1
                n_saved = _save_pair("crop_residue", digest, bgr, mask, sp_dst, img_size, repeat=repeat)
                counts[sp_dst] += n_saved
                per_source["crop_residue"][sp_dst] += n_saved

    # 3. Straw bale/swath scenes (straw_rtpbz - balanced cap)
    sr_dir = ROOT / "data" / "roboflow" / "straw_rtpbz"
    if (sr_dir / "data.yaml").exists():
        names = _read_names(sr_dir)
        pos_ids = {i for i, n in enumerate(names) if n.strip().lower() in STRAW_RTPBZ_LABELS}
        limits = {"train": max_straw_train, "valid": max_straw_val, "test": max_straw_test}
        per_source["straw_rtpbz"] = {"train": 0, "val": 0, "test": 0}
        for sp_src, sp_dst in (("train", "train"), ("valid", "val"), ("test", "test")):
            img_dir = sr_dir / sp_src / "images"
            lbl_dir = sr_dir / sp_src / "labels"
            if not img_dir.exists():
                continue
            candidates = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            rng.shuffle(candidates)
            saved_here = 0
            for img_p in candidates:
                if saved_here >= limits[sp_src]:
                    break
                lbl_p = lbl_dir / f"{img_p.stem}.txt"
                if not lbl_p.exists():
                    continue
                raw = img_p.read_bytes()
                digest = hashlib.sha1(raw).hexdigest()
                if digest in seen_sha1:
                    continue
                bgr = cv2.imread(str(img_p), cv2.IMREAD_COLOR)
                if bgr is None:
                    continue
                h, w = bgr.shape[:2]
                mask, has_pos, _ = _rasterize_polygons(lbl_p, pos_ids, h, w)
                if not has_pos:
                    continue
                seen_sha1.add(digest)
                n_saved = _save_pair("straw_rtpbz", digest, bgr, mask, sp_dst, img_size)
                counts[sp_dst] += n_saved
                per_source["straw_rtpbz"][sp_dst] += n_saved
                saved_here += 1

    meta = {
        "sources": [
            "agriculture_waste (Wheat Straw, Paddy Straw, Corn Cobs, Rice Husk, SugarCane polygons + negatives)",
            "crop_residue (CC BY 4.0 field stubble/straw)",
            "straw_rtpbz (CC BY 4.0 straw swaths/bales, balanced cap)",
        ],
        "splits": counts,
        "per_source": per_source,
        "image_size": img_size,
        "dedup": "sha1_unique_across_all_splits",
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-straw", type=int, default=220)
    parser.add_argument("--val-straw", type=int, default=75)
    parser.add_argument("--test-straw", type=int, default=100)
    args = parser.parse_args()
    print(json.dumps(prepare_dataset(args.train_straw, args.val_straw, args.test_straw), indent=2))
