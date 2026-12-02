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
except (ImportError, OSError) as exc:
    import logging
    logging.getLogger(__name__).warning(
        "PyTorch is unavailable; using demo segmentation mode: %s", exc
    )
    TORCH_AVAILABLE = False

from app.config import CHECKPOINT_DIR, GLOBAL_SEED

SEG_CHECKPOINT = CHECKPOINT_DIR / "seg_resnet50.pt"
SEG_FP16_CHECKPOINT = CHECKPOINT_DIR / "seg_resnet50_fp16.pt"


# ---------------------------------------------------------------------------
# Demo / heuristic segmentation (no model weights needed)
# ---------------------------------------------------------------------------

def _heuristic_mask(bgr: np.ndarray) -> np.ndarray:
    """
    Multi-feature colour-and-texture heuristic residue mask (used only when
    no trained ResNet-50 U-Net weights are mounted in the container).

    Combines:
      1. Warm straw HSV range (dry golden, tan, pale beige stubble)
      2. CIE LAB warm yellow-brown bias (b* > 128 and b* >= a* - 2)
      3. Green live-vegetation exclusion (excess green check) & dark-mud floor
    Returns a binary uint8 mask (255 = residue, 0 = background).
    """
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    _, a_ch, b_ch = cv2.split(lab)

    # Suppress bright lush green live leaves (excess green in BGR)
    b_pix, g_pix, r_pix = cv2.split(bgr.astype(np.int16))
    not_live_green = (2 * g_pix - r_pix - b_pix) < 28

    # Dry golden/tan/pale straw in HSV or CIE LAB warm biomass channel
    hsv_straw = (h >= 8) & (h <= 38) & (s >= 22) & (s <= 195) & (v >= 55)
    lab_straw = (b_ch >= 130) & (b_ch.astype(np.int16) - a_ch.astype(np.int16) >= 3) & (v >= 65)

    residue = (hsv_straw | lab_straw) & not_live_green

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    cleaned = cv2.morphologyEx(residue.astype(np.uint8), cv2.MORPH_OPEN, kernel)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel)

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

_loaded_model = None
_loaded_device = None


def _load_model(device: str) -> Optional[object]:
    global _loaded_model, _loaded_device
    if not TORCH_AVAILABLE:
        return None
    if _loaded_model is not None and _loaded_device == device:
        return _loaded_model
    for ckpt_path in (SEG_CHECKPOINT, SEG_FP16_CHECKPOINT):
        if not ckpt_path.exists():
            continue
        try:
            model = torch.jit.load(str(ckpt_path), map_location=device)
            model.eval()
            _loaded_model = model
            _loaded_device = device
            return model
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Failed to load segmentation checkpoint %s: %s", ckpt_path.name, exc)
    return None


def _model_predict(model, bgr: np.ndarray, device: str) -> np.ndarray:
    """Run the TorchScript model; returns binary uint8 mask at original resolution."""
    import torch
    from torchvision import transforms as T

    orig_h, orig_w = bgr.shape[:2]
    # The U-Net was trained on 256x256 images. Feeding 256x256 reduces CPU convolution
    # latency by 50-100x (from 45s down to ~0.5s) and matches the model's receptive field.
    bgr_model = cv2.resize(bgr, (256, 256), interpolation=cv2.INTER_AREA)

    tf = T.Compose([
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    rgb = cv2.cvtColor(bgr_model, cv2.COLOR_BGR2RGB)
    tensor = tf(rgb).unsqueeze(0).to(device)

    with torch.no_grad():
        logits = model(tensor)          # (1, 1, 256, 256) or (1, 2, 256, 256)
    if logits.shape[1] == 1:
        prob = torch.sigmoid(logits)[0, 0].cpu().numpy()
        binary = (prob > 0.5).astype(np.uint8) * 255
    else:
        binary = (logits.argmax(dim=1)[0].cpu().numpy() > 0).astype(np.uint8) * 255

    # Upsample binary mask back to original resolution
    if binary.shape[:2] != (orig_h, orig_w):
        binary = cv2.resize(binary, (orig_w, orig_h), interpolation=cv2.INTER_NEAREST)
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

    # Work at a reduced resolution for the heuristic path so colour-space
    # operations are fast.  The mask and overlay are scaled back to the
    # original size so callers always receive correctly-sized arrays.
    orig_h, orig_w = bgr_image.shape[:2]
    WORK_DIM = 640
    longest = max(orig_h, orig_w)
    if longest > WORK_DIM:
        scale = WORK_DIM / longest
        work_w = max(1, int(round(orig_w * scale)))
        work_h = max(1, int(round(orig_h * scale)))
        work_img = cv2.resize(bgr_image, (work_w, work_h), interpolation=cv2.INTER_AREA)
    else:
        work_img = bgr_image
        scale = 1.0

    model = _load_model(device)
    if model is not None:
        # Model already expects any size; run on full pipeline image
        mask       = _model_predict(model, bgr_image, device)
        model_used = "ResNet50-UNet (trained)"
        mode       = "full"
    else:
        mask       = _heuristic_mask(work_img)
        model_used = "colour-heuristic (no trained checkpoint found)"
        mode       = "demo"
        # Scale mask back to original dimensions
        if scale != 1.0:
            mask = cv2.resize(mask, (orig_w, orig_h), interpolation=cv2.INTER_NEAREST)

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
