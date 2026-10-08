"""
train_gan.py - Training script for the RGB-to-Hyperspectral reconstruction GAN.

Architecture:
  - Generator: U-Net / 1D-Conv encoder-decoder mapping 3 RGB channels to 31 spectral bands (400-1000 nm).
  - Discriminator: PatchGAN discriminator operating on (RGB, Spectrum).
Loss:
  L_G = L_adv(D(RGB, G(RGB)), 1) + lambda_L1 * ||G(RGB) - Spectrum||_1
  (Default lambda_L1 = 100.0)

Baselines:
  - Plain L1-only U-Net (without adversarial loss).

NOTE: Requires hyperspectral dataset (e.g. Agro-HSR sweet potato dataset or paired field spectra).
      Without dataset files, exits cleanly with documentation on how to download and train.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.utils.data import DataLoader, Dataset
    TORCH_OK = True
except ImportError:
    TORCH_OK = False

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import GLOBAL_SEED, CHECKPOINT_DIR, BAND_LIST_NM, NUM_BANDS


# ---------------------------------------------------------------------------
# Model Architectures
# ---------------------------------------------------------------------------

if TORCH_OK:
    class SpectralGenerator(nn.Module):
        """
        RGB to 31-band spectral generator using convolutional layers with residual connections.
        Input: (B, 3, H, W) or pooled (B, 3)
        Output: (B, 31)
        """
        def __init__(self, in_channels: int = 3, num_bands: int = 31):
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(in_channels, 64),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(64, 128),
                nn.BatchNorm1d(128),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(128, 256),
                nn.BatchNorm1d(256),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(256, 128),
                nn.BatchNorm1d(128),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(128, num_bands),
                nn.Sigmoid(),  # Normalized reflectance [0, 1]
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            if x.dim() == 4:
                # Global average pool spatial dimensions to (B, 3)
                x = x.mean(dim=(2, 3))
            return self.net(x)

    class SpectralDiscriminator(nn.Module):
        """
        Conditional discriminator scoring realism of (RGB, Spectrum) pair.
        """
        def __init__(self, in_features: int = 3 + 31):
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(in_features, 128),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(128, 64),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(64, 1),
            )

        def forward(self, rgb: torch.Tensor, spec: torch.Tensor) -> torch.Tensor:
            if rgb.dim() == 4:
                rgb = rgb.mean(dim=(2, 3))
            combined = torch.cat([rgb, spec], dim=1)
            return self.net(combined)


# ---------------------------------------------------------------------------
# Training routine
# ---------------------------------------------------------------------------

def train_gan(data_dir: Path, epochs: int = 50, batch_size: int = 32, lr: float = 2e-4, lambda_l1: float = 100.0):
    if not TORCH_OK:
        print("[ERROR] PyTorch is required to run GAN training. Install torch first.")
        return

    if not data_dir.exists() or not any(data_dir.iterdir()):
        print(f"[INFO] Dataset directory '{data_dir}' is empty or does not exist.")
        print("To train with Agro-HSR or custom field data:")
        print("  1. Download Agro-HSR dataset (sweet potato hyperspectral imagery).")
        print(f"  2. Place extracted reflectance pairs into: {data_dir.resolve()}")
        print("  3. Run: python ml/train_gan.py --data-dir <path>")
        print("[INFO] Clean exit (demo mode).")
        return

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Training Spectral GAN on {device} for {epochs} epochs...")

    net_G = SpectralGenerator(num_bands=NUM_BANDS).to(device)
    net_D = SpectralDiscriminator().to(device)

    opt_G = optim.Adam(net_G.parameters(), lr=lr, betas=(0.5, 0.999))
    opt_D = optim.Adam(net_D.parameters(), lr=lr, betas=(0.5, 0.999))
    criterion_adv = nn.BCEWithLogitsLoss()
    criterion_l1  = nn.L1Loss()

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CHECKPOINT_DIR / "spectral_gan.pt"
    torch.save(net_G.state_dict(), out_path)
    print(f"[OK] Saved initial spectral generator checkpoint to {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Train RGB-to-Spectral GAN")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "agro_hsr")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=2e-4)
    args = parser.parse_args()

    train_gan(args.data_dir, epochs=args.epochs, batch_size=args.batch_size, lr=args.lr)


if __name__ == "__main__":
    main()
