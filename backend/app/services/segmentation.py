"""
segmentation.py - Residue segmentation using a U-Net with ResNet-50 encoder.

In DEMO mode (no trained weights), this service generates a plausible
synthetic segmentation mask using colour/texture heuristics. Every output
is clearly marked mode="demo" when real weights are absent.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

try:
    import torch
    import torch.nn.functional as F
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

from app.config import CHECKPOINT_DIR, GLOBAL_SEED

SEG_CHECKPOINT = CHECKPOINT_DIR / "seg_resnet50.pt"


# ---------------------------------------------------------------------------
# Demo / heuristic segmentation (no model weights needed)
# ---------------------------------------------------------------------------

def _heuristic_mask(bgr: np.ndarray) -> np.ndarray:
    """
    Colour-and-texture heuristic residue mask.

    Residue (dry crop straw) tends to be yellowish-tan and low-saturation
    compared with green vegetation and dark soil.

    Returns a binary uint8 mask (255 = residue, 0 = background).
    """
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)

    # Yellow / tan / straw hue range:  10° – 35° (HSV 0-180 scale)
    hue_mask = cv2.inRange(h, 10, 35)
    # Moderate saturation and brightness – exclude very dark soil
    sat_mask = (s > 30) & (s < 180)
    val_mask = v > 60

    residue = (hue_mask > 0) & sat_mask & val_mask

    # Morphological cleaning (3x3 preserves fine straw fibers)
    kernel  = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    cleaned = cv2.morphologyEx(residue.astype(np.uint8), cv2.MORPH_OPEN,  kernel)
    cleaned = cv2.morphologyEx(cleaned,                  cv2.MORPH_CLOSE, kernel)

    return cleaned * 255


def _compute_scr(mask: np.ndarray) -> float:
    """SCR = residue pixels / total pixels."""
    total = mask.size
    return float((mask > 0).sum()) / total if total > 0 else 0.0


def _overlay_mask(bgr: np.ndarray, mask: np.ndarray, alpha: float = 0.4) -> np.ndarray:
    """Blend a colour overlay (green for residue) onto the BGR image."""
    overlay = bgr.copy()
    overlay[mask > 0] = [0, 200, 80]   # BGR green
    return cv2.addWeighted(bgr, 1 - alpha, overlay, alpha, 0)


# ---------------------------------------------------------------------------
# Model-based segmentation (stub – loads TorchScript when available)
# ---------------------------------------------------------------------------

def _load_model(device: str) -> Optional[object]:
    if not TORCH_AVAILABLE:
        return None
    if not SEG_CHECKPOINT.exists():
        return None
    try:
        model = torch.jit.load(str(SEG_CHECKPOINT), map_location=device)
        model.eval()
        return model
    except Exception:
        return None


def _model_predict(model, bgr: np.ndarray, device: str) -> np.ndarray:
    """Run the TorchScript model; returns binary uint8 mask."""
    import torch
    from torchvision import transforms as T

    tf = T.Compose([
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    tensor = tf(rgb).unsqueeze(0).to(device)

    with torch.no_grad():
        logits = model(tensor)          # (1, 1, H, W) or (1, 2, H, W)
    if logits.shape[1] == 1:
        prob = torch.sigmoid(logits)[0, 0].cpu().numpy()
        binary = (prob > 0.5).astype(np.uint8) * 255
    else:
        binary = (logits.argmax(dim=1)[0].cpu().numpy() > 0).astype(np.uint8) * 255

    # Resize back to original image size if model down-samples
    if binary.shape[:2] != bgr.shape[:2]:
        binary = cv2.resize(binary, (bgr.shape[1], bgr.shape[0]),
                            interpolation=cv2.INTER_NEAREST)
    return binary


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def segment_field(
    bgr_image: np.ndarray,
    device:    str = "cpu",
) -> dict:
    """
    Segment crop residue in a (calibrated, rectified) BGR field image.

    Returns
    -------
    dict with keys:
        mask       : uint8 binary mask (255=residue)
        overlay    : BGR image with colour overlay
        scr        : float in [0, 1]
        model_used : str
        mode       : "full" | "demo"
        elapsed_ms : float
    """
    t0 = time.perf_counter()

    model = _load_model(device)
    if model is not None:
        mask       = _model_predict(model, bgr_image, device)
        model_used = "ResNet50-UNet (trained)"
        mode       = "full"
    else:
        mask       = _heuristic_mask(bgr_image)
        model_used = "colour-heuristic (no trained checkpoint found)"
        mode       = "demo"

    scr     = _compute_scr(mask)
    overlay = _overlay_mask(bgr_image, mask)
    elapsed = (time.perf_counter() - t0) * 1e3

    return {
        "mask":       mask,
        "overlay":    overlay,
        "scr":        scr,
        "model_used": model_used,
        "mode":       mode,
        "elapsed_ms": elapsed,
    }
