"""
generate_figures.py - Generate calibration, segmentation, and spectral before/after figures.

Saves:
  - docs/figures/calibration_before_after.png
  - docs/figures/segmentation_overlay.png
  - docs/figures/spectral_curve.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import BAND_LIST_NM
from app.services.calibration import detect_and_calibrate
from app.services.segmentation import segment_field
from app.services.spectral_gan import predict_spectrum

DOCS_FIG = ROOT.parent / "docs" / "figures"
DOCS_FIG.mkdir(parents=True, exist_ok=True)


def generate_figures():
    # 1. Create a synthetic quadrant image with a perspective card
    h, w = 480, 640
    img = np.full((h, w, 3), (45, 60, 85), dtype=np.uint8)  # Soil

    # Add residue straws
    rng = np.random.default_rng(123)
    for _ in range(400):
        x1, y1 = int(rng.integers(10, w - 10)), int(rng.integers(10, h - 10))
        x2, y2 = int(np.clip(x1 + rng.integers(-40, 40), 0, w - 1)), int(np.clip(y1 + rng.integers(-40, 40), 0, h - 1))
        cv2.line(img, (x1, y1), (x2, y2), (130, 190, 225), 3)

    # Place a reference card
    pts = np.array([[220, 180], [380, 170], [395, 270], [210, 280]], dtype=np.int32)
    cv2.fillPoly(img, [pts], (245, 245, 245))
    cv2.polylines(img, [pts], True, (40, 40, 40), 2)

    # 2. Calibration
    calib = detect_and_calibrate(img)
    warped = calib.warped_image if calib.detected and calib.warped_image is not None else img

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    axes[0].set_title("Input Field Image (Perspective with Card)")
    axes[0].axis("off")

    axes[1].imshow(cv2.cvtColor(warped, cv2.COLOR_BGR2RGB))
    axes[1].set_title(f"Rectified Orthogonal View (detected={calib.detected})")
    axes[1].axis("off")

    fig.tight_layout()
    calib_fig_path = DOCS_FIG / "calibration_before_after.png"
    fig.savefig(str(calib_fig_path), dpi=150)
    plt.close(fig)
    print(f"[OK] Saved {calib_fig_path}")

    # 3. Segmentation overlay
    seg = segment_field(warped)
    overlay = seg["overlay"]

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].imshow(cv2.cvtColor(warped, cv2.COLOR_BGR2RGB))
    axes[0].set_title("Rectified Field")
    axes[0].axis("off")

    axes[1].imshow(cv2.cvtColor(overlay, cv2.COLOR_BGR2RGB))
    axes[1].set_title(f"Residue Mask Overlay (SCR={seg['scr']:.1%})")
    axes[1].axis("off")

    fig.tight_layout()
    seg_fig_path = DOCS_FIG / "segmentation_overlay.png"
    fig.savefig(str(seg_fig_path), dpi=150)
    plt.close(fig)
    print(f"[OK] Saved {seg_fig_path}")

    # 4. Spectral curve
    spec = predict_spectrum(warped, seg["mask"])
    bands = BAND_LIST_NM
    reflectances = [b["reflectance"] for b in spec["bands"]]
    idx960 = BAND_LIST_NM.index(960)
    idx980 = BAND_LIST_NM.index(980)
    r970 = 0.5 * (reflectances[idx960] + reflectances[idx980])

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(bands, reflectances, marker="o", color="#1e3a2f", linewidth=2, label="Reconstructed Spectrum (31 bands)")
    ax.axvline(680, color="#b85d38", linestyle="--", alpha=0.8, label="680 nm (Lignin absorption)")
    ax.axvspan(960, 980, color="#2980b9", alpha=0.15, label="960–980 nm (Water absorption region)")
    ax.plot([970], [r970], marker="s", color="#2980b9", markersize=8, label=f"970 nm interpolated (R={r970:.3f})")

    ax.set_xlabel("Wavelength (nm)")
    ax.set_ylabel("Normalized Reflectance")
    ax.set_title("Reconstructed Hyperspectral Profile (400–1000 nm) — Simulated")
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(loc="upper left", fontsize=8)

    fig.tight_layout()
    spec_fig_path = DOCS_FIG / "spectral_curve.png"
    fig.savefig(str(spec_fig_path), dpi=150)
    plt.close(fig)
    print(f"[OK] Saved {spec_fig_path}")


if __name__ == "__main__":
    generate_figures()
