"""
detection.py - Residue & crop object detection using Ultralytics YOLO11 (Phase 3A).
"""
from __future__ import annotations

import logging
import time
from typing import Optional

import numpy as np

from app.config import CHECKPOINT_DIR

logger = logging.getLogger("detection")
DETECTOR_CHECKPOINT = CHECKPOINT_DIR / "roboflow_detector" / "weights" / "best.pt"

_detector_model = None
_detector_loaded = False


def _load_detector():
    global _detector_model, _detector_loaded
    if _detector_loaded:
        return _detector_model
    _detector_loaded = True
    if not DETECTOR_CHECKPOINT.exists():
        return None
    try:
        from ultralytics import YOLO
        _detector_model = YOLO(str(DETECTOR_CHECKPOINT))
        return _detector_model
    except Exception as exc:
        logger.warning("YOLO detector failed to load: %s", exc)
        _detector_model = None
        return None


def detect_residues(bgr: np.ndarray, conf: float = 0.25) -> dict:
    """Run YOLO object detection; returns normalized bounding boxes [0..1] cleanly."""
    t0 = time.perf_counter()
    model = _load_detector()
    if model is None:
        return {
            "available": False,
            "model_used": "unavailable",
            "instance_count": 0,
            "detections": [],
            "elapsed_ms": (time.perf_counter() - t0) * 1e3,
            "note": "YOLO detector checkpoint not installed on host.",
        }

    h, w = bgr.shape[:2]
    results = model.predict(source=bgr, conf=conf, imgsz=320, device="cpu", verbose=False)
    detections: list[dict] = []
    if results:
        r0 = results[0]
        names = r0.names
        if r0.boxes is not None and len(r0.boxes) > 0:
            xyxy = r0.boxes.xyxy.cpu().numpy()
            confs = r0.boxes.conf.cpu().numpy()
            clss = r0.boxes.cls.cpu().numpy()
            for box, c, cls_id in zip(xyxy, confs, clss):
                x1, y1, x2, y2 = box
                detections.append({
                    "class_name": str(names.get(int(cls_id), str(int(cls_id)))),
                    "confidence": round(float(c), 4),
                    "bbox_norm": [
                        round(float(max(0.0, x1 / max(1, w))), 4),
                        round(float(max(0.0, y1 / max(1, h))), 4),
                        round(float(min(1.0, x2 / max(1, w))), 4),
                        round(float(min(1.0, y2 / max(1, h))), 4),
                    ],
                })

    return {
        "available": True,
        "model_used": "yolo11n-roboflow-unified",
        "instance_count": len(detections),
        "detections": detections,
        "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 1),
        "note": "Experimental YOLO11 detection across crop/weed/straw_residue/other classes (1-epoch baseline unless retrained).",
    }
