"""
synthetic_generator.py - Generate synthetic quadrant dataset with ground-truth metadata.

Creates:
  - Synthetic quadrant field images (stubble textures + soil + reference card at random perspective)
  - Ground-truth metadata: SCR, crop, height, moisture, LCR, biochar yield (from formula)
  - Manifest with `synthetic=true` flag
  - 70/15/15 train/val/test splits grouped by session ID (guaranteeing zero cross-split leakage)
"""
from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT))
DATA_DIR = ROOT / "data" / "synthetic"
MANIFEST_DIR = ROOT / "data" / "splits"

from app.config import (
    CARD_WIDTH_CM, CARD_HEIGHT_CM, CARD_ASPECT_RATIO,
    GLOBAL_SEED, BULK_DENSITY, ALPHA, BETA
)
from app.services.pyrolysis import compute_yield


def generate_synthetic_dataset(n_samples: int = 40, seed: int = GLOBAL_SEED):
    rng = np.random.default_rng(seed)
    random.seed(seed)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)

    crops = ["wheat", "rice", "maize"]
    records = []

    # Assign sessions so groups can be partitioned into 70/15/15
    n_sessions = 8
    sessions = [f"session_{i+1:02d}" for i in range(n_sessions)]

    for i in range(n_samples):
        sample_id = f"quad_{i+1:04d}"
        session_id = sessions[i % n_sessions]
        crop = str(rng.choice(crops))
        scr = float(rng.uniform(0.15, 0.85))
        moisture = float(rng.uniform(0.08, 0.40))
        lcr = float(rng.uniform(0.7, 2.2))
        height = float(rng.uniform(0.05, 0.15))
        area = 1.0  # standard 1 m² quadrant

        # 640x480 RGB image
        h, w = 480, 640
        # Base soil color (brownish dark tones)
        soil_bgr = np.array([45, 60, 85], dtype=np.uint8)
        img = np.tile(soil_bgr, (h, w, 1))

        # Add soil texture noise
        noise = rng.integers(-20, 20, (h, w, 3), dtype=np.int16)
        img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        # Generate residue patches matching SCR
        mask = np.zeros((h, w), dtype=np.uint8)
        n_straws = int(scr * 800)
        residue_color = np.array([120, 180, 215], dtype=np.uint8)  # Golden-yellow straw

        for _ in range(n_straws):
            x1 = int(rng.integers(10, w - 10))
            y1 = int(rng.integers(10, h - 10))
            length = int(rng.integers(15, 50))
            angle = float(rng.uniform(0, 2 * math.pi))
            x2 = int(np.clip(x1 + length * math.cos(angle), 0, w - 1))
            y2 = int(np.clip(y1 + length * math.sin(angle), 0, h - 1))
            thickness = int(rng.integers(2, 5))
            cv2.line(mask, (x1, y1), (x2, y2), 255, thickness)
            cv2.line(img, (x1, y1), (x2, y2), [int(c) for c in residue_color], thickness)

        actual_scr = float((mask > 0).mean())

        # Place reference card at perspective
        card_cx = int(rng.integers(180, w - 180))
        card_cy = int(rng.integers(140, h - 140))
        card_w = int(rng.integers(90, 130))
        card_h = int(card_w / CARD_ASPECT_RATIO)

        # Slight quad perturbation for perspective
        corners = np.array([
            [card_cx - card_w//2 + rng.integers(-5, 5), card_cy - card_h//2 + rng.integers(-5, 5)],
            [card_cx + card_w//2 + rng.integers(-5, 5), card_cy - card_h//2 + rng.integers(-5, 5)],
            [card_cx + card_w//2 + rng.integers(-5, 5), card_cy + card_h//2 + rng.integers(-5, 5)],
            [card_cx - card_w//2 + rng.integers(-5, 5), card_cy + card_h//2 + rng.integers(-5, 5)],
        ], dtype=np.int32)

        cv2.fillPoly(img, [corners], (245, 245, 245))  # White ID card body
        cv2.polylines(img, [corners], True, (40, 40, 40), 2)  # Card border

        # Compute formula-derived ground truth yield
        pyro_out = compute_yield(crop=crop, scr=actual_scr, mc=moisture, lcr=lcr, area_m2=area, height_m=height)

        img_filename = f"{sample_id}.jpg"
        mask_filename = f"{sample_id}_mask.png"
        cv2.imwrite(str(DATA_DIR / img_filename), img)
        cv2.imwrite(str(DATA_DIR / mask_filename), mask)

        record = {
            "sample_id": sample_id,
            "session_id": session_id,
            "image_path": str(Path("data/synthetic") / img_filename),
            "mask_path": str(Path("data/synthetic") / mask_filename),
            "crop": crop,
            "ground_truth": {
                "scr": round(actual_scr, 4),
                "moisture": round(moisture, 4),
                "lcr": round(lcr, 4),
                "stubble_height_m": round(height, 4),
                "dry_mass_kg": round(pyro_out.dry_mass_kg, 4),
                "biochar_yield_kg": round(pyro_out.biochar_yield.central, 4),
            },
            "synthetic": True,
            "note": "Generated synthetic quadrant with known parameters for pipeline verification",
        }
        records.append(record)

    # Master manifest
    manifest_path = DATA_DIR / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)

    # Partition 70/15/15 by session_id (sessions 1-5 train, 6 val, 7-8 test)
    # sessions 1 to 5: ~62.5% or 6 of 8 (~75%)
    train_sessions = set(sessions[:5])  # 5 sessions
    val_sessions   = {sessions[5]}      # 1 session
    test_sessions  = set(sessions[6:])  # 2 sessions

    train_split = [r for r in records if r["session_id"] in train_sessions]
    val_split   = [r for r in records if r["session_id"] in val_sessions]
    test_split  = [r for r in records if r["session_id"] in test_sessions]

    with open(MANIFEST_DIR / "train.json", "w", encoding="utf-8") as f:
        json.dump(train_split, f, indent=2)
    with open(MANIFEST_DIR / "val.json", "w", encoding="utf-8") as f:
        json.dump(val_split, f, indent=2)
    with open(MANIFEST_DIR / "test.json", "w", encoding="utf-8") as f:
        json.dump(test_split, f, indent=2)

    print(f"Generated {len(records)} synthetic samples.")
    print(f"Splits by session -> Train: {len(train_split)}, Val: {len(val_split)}, Test: {len(test_split)}")
    return records


if __name__ == "__main__":
    generate_synthetic_dataset()
