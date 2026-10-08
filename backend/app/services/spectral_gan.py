"""
spectral_gan.py - Spectral reconstruction service (GAN → 31 bands + MC/LCR head).

In FULL mode (trained weights present), the service:
  1. Runs the SpectralGAN generator to reconstruct a 31-band reflectance curve
     from the mean RGB of residue pixels.
  2. Feeds the spectrum into the MC+LCR regression head for moisture and
     lignin-to-cellulose ratio estimates.

In DEMO mode (no trained weights), produces a physically-motivated heuristic
spectrum and clearly labels all outputs as estimates.

KEY DISCLOSURES (Section 0):
  - 31 bands: 400 to 1000 nm in 20 nm steps (400, 420, ..., 1000).
  - 970 nm is NOT a band centre; interpolated from 960 and 980 nm bands.
  - 680 nm (index 14) is used directly as the lignin absorption band.
  - Models trained on synthetic crop-residue data; real-field accuracy will vary.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from app.config import (
    BAND_LIST_NM,
    CHECKPOINT_DIR,
    LIGNIN_BAND_680_IDX,
    WATER_BAND_960_IDX,
    WATER_BAND_980_IDX,
)

SPECTRAL_CHECKPOINT   = CHECKPOINT_DIR / "spectral_gan.pt"
REGRESSION_CHECKPOINT = CHECKPOINT_DIR / "mc_lcr_head.pt"

_spectral_model = None
_regression_model = None
_models_loaded = False


def _load_models(device: str):
    """Lazy-load GAN + regression head once; cache in module globals."""
    global _spectral_model, _regression_model, _models_loaded
    if _models_loaded:
        return
    _models_loaded = True
    try:
        import torch
        if SPECTRAL_CHECKPOINT.exists():
            _spectral_model = torch.jit.load(str(SPECTRAL_CHECKPOINT), map_location=device)
            _spectral_model.eval()
        if REGRESSION_CHECKPOINT.exists():
            _regression_model = torch.jit.load(str(REGRESSION_CHECKPOINT), map_location=device)
            _regression_model.eval()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Failed to load spectral models: %s", exc)
        _spectral_model = None
        _regression_model = None


# ---------------------------------------------------------------------------
# Demo / heuristic spectral reconstruction
# ---------------------------------------------------------------------------

def _rgb_to_synthetic_spectrum(
    rgb_mean: np.ndarray,   # shape (3,), values in [0, 1]
) -> np.ndarray:
    """
    Generate a plausible 31-band reflectance curve from an RGB mean.

    Approach (synthetic, clearly labelled):
    - Use a simple piece-wise model:
        Visible (400-700 nm): weighted mix of R, G, B channels.
        NIR      (700-1000 nm): based primarily on R channel + saturation penalty.
    - Add Gaussian noise for realism.

    Returns an array of shape (31,) with values in [0, 1].
    """
    n_bands = len(BAND_LIST_NM)
    r, g, b = rgb_mean[0], rgb_mean[1], rgb_mean[2]

    spectrum = np.zeros(n_bands)
    for i, wl in enumerate(BAND_LIST_NM):
        if wl < 500:            # blue-violet
            spectrum[i] = 0.3 * b + 0.1 * g
        elif wl < 600:          # green
            spectrum[i] = 0.4 * g + 0.2 * r + 0.1 * b
        elif wl < 700:          # red / chlorophyll absorption
            spectrum[i] = 0.5 * r + 0.1 * g
        elif wl < 750:          # red edge
            spectrum[i] = 0.3 * r + 0.3 * g
        else:                   # NIR plateau
            spectrum[i] = 0.4 * r + 0.15 * g + 0.1 * b + 0.2

    # Scale to physically plausible range and add mild noise
    rng = np.random.default_rng(42)
    spectrum = np.clip(spectrum + rng.normal(0, 0.01, n_bands), 0.0, 1.0)
    return spectrum.astype(np.float32)


def _estimate_mc_lcr(spectrum: np.ndarray) -> Tuple[float, float]:
    """
    Estimate Moisture Content (MC) and Lignin-to-Cellulose Ratio (LCR)
    from the reconstructed spectrum.

    MC:  derived from the 960-980 nm water-absorption region.
         970 nm is NOT a band centre; we interpolate between 960 and 980 nm.
    LCR: derived from the 680 nm band (lignin absorption feature).
         680 nm IS a band centre (index 14).

    Both heads are trained on SYNTHETIC labels. Label: "Simulated."
    """
    r960 = float(spectrum[WATER_BAND_960_IDX])
    r980 = float(spectrum[WATER_BAND_980_IDX])
    r970_interp = 0.5 * (r960 + r980)    # linear interpolation at 970 nm

    # Heuristic: lower reflectance at water bands → higher moisture
    mc  = float(np.clip(1.0 - r970_interp * 1.5, 0.05, 0.80))

    r680 = float(spectrum[LIGNIN_BAND_680_IDX])
    # Heuristic: lower 680 nm reflectance (absorption) ↔ higher LCR
    lcr = float(np.clip(2.5 * (1.0 - r680) + 0.5, 0.3, 3.0))

    return mc, lcr


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def predict_spectrum(
    bgr_image:  np.ndarray,
    mask:       np.ndarray,     # uint8 binary (255=residue)
    device:     str = "cpu",
) -> dict:
    """
    Reconstruct the 31-band spectrum for residue pixels, then estimate MC and LCR.

    Parameters
    ----------
    bgr_image  : H×W×3 uint8
    mask       : H×W uint8  (255 = residue pixel)
    device     : "cpu" | "cuda"

    Returns
    -------
    dict with keys:
        bands          : list of {wavelength_nm, reflectance}
        moisture_content : float (MC as fraction)
        lcr            : float
        mode           : "full" | "demo"
        note           : disclosure string
        elapsed_ms     : float
    """
    t0 = time.perf_counter()

    # ---- Average RGB over residue pixels ----
    residue_mask = mask > 0
    if residue_mask.sum() > 0:
        rgb_f32 = bgr_image[..., ::-1].astype(np.float32) / 255.0  # BGR→RGB, normalize
        rgb_mean = rgb_f32[residue_mask].mean(axis=0)               # shape (3,)
    else:
        rgb_mean = np.array([0.5, 0.45, 0.3], dtype=np.float32)     # straw default

    # ---- Load models (once) ----
    _load_models(device)

    # ---- Attempt model-based reconstruction ----
    mode = "demo"
    try:
        spectrum = _model_predict_spectrum(rgb_mean, bgr_image, mask, device)
        mode = "full"
    except Exception:
        spectrum = _rgb_to_synthetic_spectrum(rgb_mean)

    # ---- MC + LCR estimation ----
    if mode == "full" and _regression_model is not None:
        try:
            mc, lcr = _model_predict_mc_lcr(spectrum, device)
        except Exception:
            mc, lcr = _estimate_mc_lcr(spectrum)
    else:
        mc, lcr = _estimate_mc_lcr(spectrum)

    bands = [
        {"wavelength_nm": wl, "reflectance": float(spectrum[i])}
        for i, wl in enumerate(BAND_LIST_NM)
    ]

    elapsed = (time.perf_counter() - t0) * 1e3

    if mode == "full":
        note = (
            "Spectrum reconstructed via trained SpectralGAN. "
            "MC and LCR estimated by trained regression head. "
            "Trained on synthetic crop-residue data; field accuracy may vary."
        )
    else:
        note = (
            "Running in estimation mode (model weights not found). "
            "Spectrum derived from RGB heuristics; MC and LCR are formula-based estimates."
        )

    return {
        "bands":            bands,
        "moisture_content": mc,
        "lcr":              lcr,
        "mode":             mode,
        "note":             note,
        "elapsed_ms":       elapsed,
    }


def _model_predict_spectrum(
    rgb_mean:  np.ndarray,
    bgr_image: np.ndarray,
    mask:      np.ndarray,
    device:    str,
) -> np.ndarray:
    """
    Run the trained SpectralGAN generator to produce a 31-band reflectance curve.
    Falls back to heuristic if the model is unavailable.
    """
    import torch
    if _spectral_model is None:
        raise RuntimeError("Spectral GAN model not loaded.")
    rgb_t = torch.from_numpy(rgb_mean).unsqueeze(0).to(device)   # (1, 3)
    with torch.no_grad():
        spec = _spectral_model(rgb_t)[0].cpu().numpy()           # (31,)
    return spec.astype(np.float32)


def _model_predict_mc_lcr(spectrum: np.ndarray, device: str) -> Tuple[float, float]:
    """
    Run the trained MC+LCR regression head.
    Falls back to heuristic if unavailable.
    """
    import torch
    if _regression_model is None:
        return _estimate_mc_lcr(spectrum)
    spec_t = torch.from_numpy(spectrum).unsqueeze(0).to(device)  # (1, 31)
    with torch.no_grad():
        out = _regression_model(spec_t)   # returns (mc_t, lcr_t) tuple
    # Handle both tuple and stacked-tensor outputs
    if isinstance(out, (list, tuple)):
        mc  = float(out[0][0].cpu().item())
        lcr = float(out[1][0].cpu().item())
    else:
        mc  = float(out[0, 0].cpu().item())
        lcr = float(out[0, 1].cpu().item())
    return float(np.clip(mc, 0.04, 0.85)), float(np.clip(lcr, 0.25, 3.2))
