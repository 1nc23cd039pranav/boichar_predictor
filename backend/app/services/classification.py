"""
classification.py - Agricultural residue image classification service (Phase 2).
Uses trained EfficientNet-B0 checkpoint when available; rejects low-confidence images as 'unknown'.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from app.config import CHECKPOINT_DIR

CLS_CHECKPOINT = CHECKPOINT_DIR / "residue_classifier.pt"

_cls_bundle: Optional[dict] = None


def _load_classifier():
    global _cls_bundle
    if _cls_bundle is not None:
        return _cls_bundle
    if not CLS_CHECKPOINT.exists():
        return None
    try:
        import torch
        import torch.nn as nn
        from torchvision import models

        ckpt = torch.load(str(CLS_CHECKPOINT), map_location="cpu", weights_only=False)
        classes = ckpt["classes"]
        model = models.efficientnet_b0(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier = nn.Sequential(nn.Dropout(p=0.25), nn.Linear(in_features, len(classes)))
        model.load_state_dict(ckpt["state_dict"])
        model.eval()
        _cls_bundle = {
            "model": model,
            "classes": classes,
            "input_size": int(ckpt.get("input_size", 160)),
            "threshold": float(ckpt.get("confidence_threshold", 0.45)),
            "version": ckpt.get("version", "efficientnet-b0-v1"),
        }
        return _cls_bundle
    except Exception:
        return None


def classify_residue(bgr: np.ndarray, threshold_override: Optional[float] = None) -> dict:
    """Classify residue image into 6 categories + unknown/unsupported threshold rejection."""
    bundle = _load_classifier()
    ts = datetime.now(timezone.utc).isoformat()
    if bundle is None:
        return {
            "predicted_category": "unknown",
            "confidence": 0.0,
            "is_supported": False,
            "alternatives": [],
            "model_version": "untrained-unavailable",
            "threshold": 0.45,
            "timestamp": ts,
            "note": "Classifier checkpoint not loaded (experimental/unavailable).",
        }

    import torch
    from torchvision import transforms as T
    from PIL import Image

    sz = bundle["input_size"]
    tf = T.Compose([
        T.Resize((sz, sz)),
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    tensor = tf(Image.fromarray(rgb)).unsqueeze(0)

    with torch.no_grad():
        logits = bundle["model"](tensor)
        probs = torch.softmax(logits, dim=1)[0].cpu().numpy()

    classes: list[str] = bundle["classes"]
    order = np.argsort(probs)[::-1]
    top_idx = int(order[0])
    top_prob = float(probs[top_idx])
    thresh = threshold_override if threshold_override is not None else bundle["threshold"]

    supported = top_prob >= thresh
    predicted = classes[top_idx] if supported else "unknown"
    alternatives = [
        {"category": classes[int(i)], "confidence": round(float(probs[int(i)]), 4)}
        for i in order[:3]
    ]

    return {
        "predicted_category": predicted,
        "confidence": round(top_prob, 4),
        "is_supported": supported,
        "alternatives": alternatives,
        "model_version": bundle["version"],
        "threshold": thresh,
        "timestamp": ts,
        "note": (
            f"Classified via {bundle['version']} trained on CC BY 4.0 Agriculture Waste patches."
            if supported
            else f"Max confidence ({top_prob:.2f}) is below threshold ({thresh:.2f}); treated as unknown/unsupported."
        ),
    }
