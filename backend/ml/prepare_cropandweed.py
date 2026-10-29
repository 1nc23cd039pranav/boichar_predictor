"""Prepare CropAndWeed semantic masks for vegetation pretraining.

CropAndWeed labels standing crops and weeds. This script deliberately maps every
non-background mask pixel to one vegetation class; it does not claim residue
ground truth.

Expected source layout after running CropAndWeed's setup.py:
  <source>/images/
  <source>/labelIds/<variant>/

Usage:
  python ml/prepare_cropandweed.py --source-dir data/cropandweed
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path

import cv2
import numpy as np


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
MASK_SUFFIXES = IMAGE_SUFFIXES


def _index_files(directory: Path, suffixes: set[str]) -> dict[str, Path]:
    return {
        path.stem.lower(): path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in suffixes
    }


def prepare(source_dir: Path, output_dir: Path, val_fraction: float, seed: int) -> dict:
    image_dir = source_dir / "images"
    if not image_dir.exists():
        raise FileNotFoundError(f"Image directory not found: {image_dir}")

    images = _index_files(image_dir, IMAGE_SUFFIXES)
    masks = {
        path.stem.lower(): path
        for path in (source_dir / "labelIds").rglob("*")
        if path.is_file() and path.suffix.lower() in MASK_SUFFIXES
    }
    pairs = sorted((key, images[key], masks[key]) for key in images.keys() & masks.keys())
    if not pairs:
        raise RuntimeError("No matching image/mask pairs found under images/ and labelIds/.")

    random.Random(seed).shuffle(pairs)
    split_at = max(1, int(len(pairs) * (1.0 - val_fraction)))
    splits = {"train": pairs[:split_at], "val": pairs[split_at:]}
    records: dict[str, list[dict]] = {}

    for split, split_pairs in splits.items():
        split_image_dir = output_dir / split / "images"
        split_mask_dir = output_dir / split / "masks"
        split_image_dir.mkdir(parents=True, exist_ok=True)
        split_mask_dir.mkdir(parents=True, exist_ok=True)
        records[split] = []
        for index, (stem, image_path, mask_path) in enumerate(split_pairs):
            image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
            mask = cv2.imread(str(mask_path), cv2.IMREAD_UNCHANGED)
            if image is None or mask is None:
                continue
            if mask.ndim == 3:
                mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
            name = f"cropandweed_{index:06d}"
            out_image = split_image_dir / f"{name}.jpg"
            out_mask = split_mask_dir / f"{name}.png"
            shutil.copyfile(image_path, out_image)
            vegetation = (mask > 0).astype(np.uint8) * 255
            if not cv2.imwrite(str(out_mask), vegetation):
                raise RuntimeError(f"Could not write mask: {out_mask}")
            records[split].append({
                "image": str(out_image.relative_to(output_dir)),
                "mask": str(out_mask.relative_to(output_dir)),
                "source": str(image_path),
                "label_semantics": "standing crop and weed vegetation proxy",
            })

    (output_dir / "manifest.json").write_text(json.dumps({
        "dataset": "CropAndWeed",
        "purpose": "vegetation pretraining proxy for residue segmentation",
        "source": str(source_dir),
        "splits": {key: len(value) for key, value in records.items()},
        "records": records,
    }, indent=2))
    return {key: len(value) for key, value in records.items()}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("data/cropandweed_processed"))
    parser.add_argument("--val-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if not 0.05 <= args.val_fraction <= 0.5:
        raise ValueError("--val-fraction must be between 0.05 and 0.5")
    print(prepare(args.source_dir, args.output_dir, args.val_fraction, args.seed))


if __name__ == "__main__":
    main()
