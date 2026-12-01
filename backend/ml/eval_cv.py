"""
eval_cv.py - Evaluate YOLO11n detector on detector_clean test split and
ResNet-50 U-Net / HSV / Otsu segmentation on held-out human-annotated residue polygon masks.
Strictly separates real field-photo benchmarks from legacy synthetic quadrant smoke tests.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT_DIR = ROOT.parent / "checkpoints"
YOLO_CKPT = CHECKPOINT_DIR / "roboflow_detector" / "weights" / "best.pt"
DET_EVAL_PATH = CHECKPOINT_DIR / "detector_eval.json"
SEG_EVAL_PATH = CHECKPOINT_DIR / "segmentation_eval.json"


def evaluate_detector(data_yaml: Path | None = None, ckpt_path: Path | None = None) -> dict:
    clean_yaml = data_yaml or (ROOT / "data" / "detector_clean" / "data.yaml")
    if not clean_yaml.exists():
        clean_yaml = ROOT / "data" / "roboflow_unified" / "data.yaml"
    weights = ckpt_path or YOLO_CKPT
    if not weights.exists() or not clean_yaml.exists():
        payload = {"status": "unavailable", "note": "YOLO weights or detector data.yaml missing."}
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        DET_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    from ultralytics import YOLO
    model = YOLO(str(weights))
    metrics = model.val(
        data=str(clean_yaml),
        split="test",
        imgsz=320,
        batch=16,
        device="cpu",
        workers=0,
        plots=False,
        project=str(CHECKPOINT_DIR),
        name="yolo_test_val",
        exist_ok=True,
    )
    box = metrics.box
    per_class = {}
    try:
        names = model.names
        for idx, ap50 in enumerate(box.ap50):
            cname = str(names.get(idx, idx)) if isinstance(names, dict) else str(names[idx])
            per_class[cname] = round(float(ap50), 4)
    except Exception:
        pass

    payload = {
        "status": "evaluated",
        "model": "yolo11n",
        "checkpoint": str(weights.name),
        "dataset": f"{clean_yaml.parent.name}/test (CC BY 4.0 4-class balanced crop/weed/straw_residue/other)",
        "classes": ["crop", "weed", "straw_residue", "other"],
        "metrics": {
            "precision": round(float(box.mp), 4),
            "recall": round(float(box.mr), 4),
            "mAP50": round(float(box.map50), 4),
            "mAP50_95": round(float(box.map), 4),
        },
        "per_class_mAP50": per_class,
        "note": f"Evaluated multi-epoch YOLO11n checkpoint ({weights.parent.parent.name}) on held-out balanced test split.",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    DET_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def _score_mask(pred: np.ndarray, gt: np.ndarray) -> tuple[float, float, float, float]:
    tp = int((pred & gt).sum())
    fp = int((pred & (1 - gt)).sum())
    fn = int(((1 - pred) & gt).sum())
    iou = (tp + 1e-6) / (tp + fp + fn + 1e-6)
    dice = (2 * tp + 1e-6) / (2 * tp + fp + fn + 1e-6)
    prec = (tp + 1e-6) / (tp + fp + 1e-6)
    rec = (tp + 1e-6) / (tp + fn + 1e-6)
    return iou, dice, prec, rec


def evaluate_segmentation_real() -> dict:
    """Evaluate ResNet-50 U-Net vs HSV heuristic vs Otsu threshold on real residue_seg/test masks."""
    sys.path.insert(0, str(ROOT))
    from app.services.segmentation import _heuristic_mask, segment_field

    test_img_dir = ROOT / "data" / "residue_seg" / "test" / "images"
    test_msk_dir = ROOT / "data" / "residue_seg" / "test" / "masks"
    img_paths = sorted(test_img_dir.glob("*.jpg")) if test_img_dir.exists() else []
    if not img_paths:
        return evaluate_segmentation_synthetic()

    unet_metrics, hsv_metrics, otsu_metrics = [], [], []
    by_source: dict[str, list[tuple[float, float, float, float]]] = {}
    mode_used = "demo"
    model_used = "unknown"

    for p in img_paths:
        mp = test_msk_dir / f"{p.stem}.png"
        if not mp.exists():
            continue
        bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
        gt_raw = cv2.imread(str(mp), cv2.IMREAD_GRAYSCALE)
        if bgr is None or gt_raw is None:
            continue
        gt = (gt_raw > 127).astype(np.uint8)

        out = segment_field(bgr)
        mode_used = out["mode"]
        model_used = out["model_used"]
        pred_unet = (out["mask"] > 127).astype(np.uint8)
        sc = _score_mask(pred_unet, gt)
        unet_metrics.append(sc)
        src_key = p.stem.split("_")[0]
        if p.stem.startswith("crop_residue"):
            src_key = "crop_residue"
        elif p.stem.startswith("straw_rtpbz"):
            src_key = "straw_rtpbz"
        elif p.stem.startswith("agri_waste"):
            src_key = "agri_waste"
        elif p.stem.startswith("agri_neg"):
            src_key = "agri_neg"
        by_source.setdefault(src_key, []).append(sc)

        pred_hsv = (_heuristic_mask(bgr) > 127).astype(np.uint8)
        hsv_metrics.append(_score_mask(pred_hsv, gt))

        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        otsu_metrics.append(_score_mask((otsu > 127).astype(np.uint8), gt))

    def _agg(rows: list[tuple[float, float, float, float]]) -> dict:
        if not rows:
            return {"iou": None, "dice": None, "precision": None, "recall": None}
        arr = np.array(rows, dtype=float)
        return {
            "iou": round(float(arr[:, 0].mean()), 4),
            "dice": round(float(arr[:, 1].mean()), 4),
            "precision": round(float(arr[:, 2].mean()), 4),
            "recall": round(float(arr[:, 3].mean()), 4),
        }

    payload = {
        "status": "evaluated_on_real_residue_masks",
        "mode": mode_used,
        "model_used": model_used,
        "dataset": f"backend/data/residue_seg/test ({len(unet_metrics)} real polygon-annotated residue & negative images)",
        "sources": "Roboflow CC BY 4.0 agriculture_waste + crop_residue + straw_rtpbz (SHA-1 deduplicated across splits)",
        "metrics": _agg(unet_metrics),
        "per_source": {k: {"n": len(v), **_agg(v)} for k, v in sorted(by_source.items())},
        "baselines": {
            "hsv_excess_red_heuristic": _agg(hsv_metrics),
            "otsu_grayscale_threshold": _agg(otsu_metrics),
        },
        "note": "Evaluated directly against human-annotated straw/crop-residue polygon masks at sigmoid threshold 0.5.",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    SEG_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def evaluate_segmentation_synthetic() -> dict:
    """Fallback synthetic benchmark when real residue_seg/test images are absent."""
    sys.path.insert(0, str(ROOT))
    from app.services.segmentation import segment_field

    synth_dir = ROOT / "data" / "synthetic"
    img_paths = sorted(synth_dir.glob("quad_*.jpg"))
    rows = []
    mode_used = "demo"
    for p in img_paths:
        mask_p = synth_dir / f"{p.stem}_mask.png"
        if not mask_p.exists():
            continue
        bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
        gt = (cv2.imread(str(mask_p), cv2.IMREAD_GRAYSCALE) > 127).astype(np.uint8)
        out = segment_field(bgr)
        mode_used = out["mode"]
        rows.append(_score_mask((out["mask"] > 127).astype(np.uint8), gt))

    arr = np.array(rows, dtype=float) if rows else np.empty((0, 4))
    payload = {
        "status": "synthetic_benchmark_only" if rows else "unavailable",
        "mode": mode_used,
        "dataset": f"backend/data/synthetic ({len(rows)} synthetic quadrants)",
        "metrics": {
            "iou": round(float(arr[:, 0].mean()), 4) if len(rows) else None,
            "dice": round(float(arr[:, 1].mean()), 4) if len(rows) else None,
            "precision": round(float(arr[:, 2].mean()), 4) if len(rows) else None,
            "recall": round(float(arr[:, 3].mean()), 4) if len(rows) else None,
        },
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    SEG_EVAL_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    print("Segmentation eval:", json.dumps(evaluate_segmentation_real(), indent=2))
