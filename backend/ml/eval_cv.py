"""
eval_detector_and_seg.py - Evaluate YOLO detector on test split and benchmark U-Net / HSV segmentation on local synthetic masks.
Strictly labels proxy vs real ground-truth scope.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT_DIR = ROOT.parent / "checkpoints"
YOLO_CKPT = CHECKPOINT_DIR / "roboflow_detector" / "weights" / "best.pt"
DET_EVAL_PATH = CHECKPOINT_DIR / "detector_eval.json"
SEG_EVAL_PATH = CHECKPOINT_DIR / "segmentation_eval.json"


def evaluate_detector() -> dict:
    data_yaml = ROOT / "data" / "roboflow_unified" / "data.yaml"
    if not YOLO_CKPT.exists() or not data_yaml.exists():
        payload = {"status": "unavailable", "note": "YOLO weights or roboflow_unified data.yaml missing."}
        DET_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    # Read recorded validation CSV + run real validation on a reproducible test sample
    from ultralytics import YOLO
    model = YOLO(str(YOLO_CKPT))
    metrics = model.val(data=str(data_yaml), split="test", imgsz=320, batch=16, device="cpu", workers=0, plots=False)
    box = metrics.box
    payload = {
        "status": "evaluated",
        "model": "yolo11n",
        "checkpoint": str(YOLO_CKPT.name),
        "dataset": "roboflow_unified/test (CC BY 4.0 merged 4-source detection set)",
        "classes": ["crop", "weed", "straw_residue", "other"],
        "metrics": {
            "precision": round(float(box.mp), 4),
            "recall": round(float(box.mr), 4),
            "mAP50": round(float(box.map50), 4),
            "mAP50_95": round(float(box.map), 4),
        },
        "note": "Baseline YOLO checkpoint trained 1 epoch on 10% fraction (needs multi-epoch GPU training for production accuracy).",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    DET_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def evaluate_segmentation_synthetic() -> dict:
    """Compute real IoU, Dice, Precision, Recall on synthetic quadrant masks (labelled explicitly synthetic)."""
    import sys
    sys.path.insert(0, str(ROOT))
    from app.services.segmentation import segment_field

    synth_dir = ROOT / "data" / "synthetic"
    img_paths = sorted(synth_dir.glob("quad_*.jpg"))
    ious, dices, precs, recs = [], [], [], []
    mode_used = "demo"

    for p in img_paths:
        mask_p = synth_dir / f"{p.stem}_mask.png"
        if not mask_p.exists():
            continue
        bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
        gt = (cv2.imread(str(mask_p), cv2.IMREAD_GRAYSCALE) > 127).astype(np.uint8)
        out = segment_field(bgr)
        mode_used = out["mode"]
        pred = (out["mask"] > 127).astype(np.uint8)
        tp = int((pred & gt).sum())
        fp = int((pred & (1 - gt)).sum())
        fn = int(((1 - pred) & gt).sum())
        ious.append((tp + 1e-6) / (tp + fp + fn + 1e-6))
        dices.append((2 * tp + 1e-6) / (2 * tp + fp + fn + 1e-6))
        precs.append((tp + 1e-6) / (tp + fp + 1e-6))
        recs.append((tp + 1e-6) / (tp + fn + 1e-6))

    payload = {
        "status": "synthetic_benchmark_only" if img_paths else "unavailable",
        "mode": mode_used,
        "dataset": f"backend/data/synthetic ({len(ious)} synthetic quadrants)",
        "metrics": {
            "iou": round(float(np.mean(ious)), 4) if ious else None,
            "dice": round(float(np.mean(dices)), 4) if dices else None,
            "precision": round(float(np.mean(precs)), 4) if precs else None,
            "recall": round(float(np.mean(recs)), 4) if recs else None,
        },
        "limitation": "Synthetic benchmark only; real post-harvest stubble field segmentation remains unvalidated pending labeled residue masks.",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    SEG_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    print("Segmentation eval:", json.dumps(evaluate_segmentation_synthetic(), indent=2))
