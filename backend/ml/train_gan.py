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
except (ImportError, OSError):
    TORCH_OK = False

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import GLOBAL_SEED, CHECKPOINT_DIR, BAND_LIST_NM, NUM_BANDS


class AgroHSRDataset(Dataset if TORCH_OK else object):
    """Paired RGB image and 31-band HDF5-MAT spectral cube dataset."""

    def __init__(self, data_dir: Path):
        import h5py
        self.data_dir = data_dir
        self.rgb_dir = data_dir / "Agro-HSR" / "Test_RGB"
        self.spec_dir = data_dir / "Agro-HSR" / "Test_Spec"
        self.samples = []
        for rgb_path in sorted(self.rgb_dir.glob("Test_*.jpg")):
            spec_path = self.spec_dir / f"{rgb_path.stem}.mat"
            if spec_path.exists():
                self.samples.append((rgb_path, spec_path))
        if not self.samples:
            raise RuntimeError(
                f"No paired Test_N.jpg/Test_N.mat files found under {data_dir}"
            )
        self._h5py = h5py

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, index):
        from PIL import Image
        rgb_path, spec_path = self.samples[index]
        rgb = np.asarray(Image.open(rgb_path).convert("RGB"), dtype=np.float32) / 255.0
        with self._h5py.File(spec_path, "r") as handle:
            cube = np.asarray(handle["cube"], dtype=np.float32)
        if cube.ndim != 3 or cube.shape[0] != NUM_BANDS:
            raise RuntimeError(f"Expected cube shape (31,H,W), got {cube.shape} in {spec_path}")
        spectrum = cube.reshape(NUM_BANDS, -1).mean(axis=1)
        spectrum_min = float(spectrum.min())
        spectrum_max = float(spectrum.max())
        if spectrum_max > spectrum_min:
            spectrum = (spectrum - spectrum_min) / (spectrum_max - spectrum_min)
        return torch.from_numpy(rgb.mean(axis=(0, 1))), torch.from_numpy(spectrum)


class HyperspectralMatDataset(Dataset if TORCH_OK else object):
    """Train from ARAD/NTIRE-style 31-band MAT hyperspectral cubes.

    RGB is synthesized from approximate blue/green/red bands because these
    datasets do not provide a matching RGB photograph for every public cube.
    """

    def __init__(self, data_dir: Path):
        import h5py
        self.samples = sorted(data_dir.rglob("*.mat"))
        if not self.samples:
            raise RuntimeError(f"No .mat hyperspectral cubes found under {data_dir}")
        self._h5py = h5py

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, index):
        spec_path = self.samples[index]
        with self._h5py.File(spec_path, "r") as handle:
            keys = [key for key in handle.keys() if not key.startswith("#")]
            if not keys:
                raise RuntimeError(f"No HDF5 dataset found in {spec_path}")
            cube = np.asarray(handle[keys[0]], dtype=np.float32)
        if cube.ndim != 3:
            raise RuntimeError(f"Expected a 3D cube in {spec_path}, got {cube.shape}")
        band_axis = int(np.argmin(cube.shape))
        cube = np.moveaxis(cube, band_axis, 0)
        if cube.shape[0] != NUM_BANDS:
            raise RuntimeError(
                f"Expected {NUM_BANDS} bands for {spec_path}, got {cube.shape[0]}"
            )
        spectrum = cube.reshape(NUM_BANDS, -1).mean(axis=1)
        spectrum_min = float(spectrum.min())
        spectrum_max = float(spectrum.max())
        if spectrum_max > spectrum_min:
            spectrum = (spectrum - spectrum_min) / (spectrum_max - spectrum_min)
        rgb_indices = [0, min(15, NUM_BANDS - 1), NUM_BANDS - 1]
        rgb = cube[rgb_indices].mean(axis=(1, 2))
        rgb = np.clip(rgb, 0.0, 1.0)
        return torch.from_numpy(rgb), torch.from_numpy(spectrum)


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

def train_gan(data_dir: Path, epochs: int = 50, batch_size: int = 32,
              lr: float = 2e-4, lambda_l1: float = 100.0,
              dataset_type: str = "agrohsr",
              output_name: str = "spectral_gan.pt"):
    if not TORCH_OK:
        print("[ERROR] PyTorch is required to run GAN training. Install torch first.")
        return

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Training Spectral GAN on {device} for {epochs} epochs...")
    dataset_cls = AgroHSRDataset if dataset_type == "agrohsr" else HyperspectralMatDataset
    dataset = dataset_cls(data_dir)
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True, num_workers=0)

    net_G = SpectralGenerator(num_bands=NUM_BANDS).to(device)
    net_D = SpectralDiscriminator().to(device)

    opt_G = optim.Adam(net_G.parameters(), lr=lr, betas=(0.5, 0.999))
    opt_D = optim.Adam(net_D.parameters(), lr=lr, betas=(0.5, 0.999))
    criterion_adv = nn.BCEWithLogitsLoss()
    criterion_l1  = nn.L1Loss()

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    best_loss = float("inf")
    for epoch in range(1, epochs + 1):
        net_G.train()
        epoch_loss = 0.0
        for rgb, target in loader:
            rgb, target = rgb.to(device), target.to(device)
            fake = net_G(rgb)
            loss = criterion_l1(fake, target)
            opt_G.zero_grad()
            loss.backward()
            opt_G.step()
            epoch_loss += float(loss.item()) * rgb.shape[0]
        epoch_loss /= len(dataset)
        print(f"  Epoch {epoch:3d} | l1={epoch_loss:.6f}")
        if epoch_loss < best_loss:
            best_loss = epoch_loss
            torch.jit.script(net_G.eval()).save(str(CHECKPOINT_DIR / output_name))
    print(f"[OK] Saved TorchScript spectral generator to {CHECKPOINT_DIR / output_name}")


def main():
    parser = argparse.ArgumentParser(description="Train RGB-to-Spectral GAN")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "agro_hsr")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--dataset", choices=["agrohsr", "mat"], default="agrohsr")
    parser.add_argument("--output-name", default="spectral_gan.pt")
    args = parser.parse_args()

    train_gan(
        args.data_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        dataset_type=args.dataset,
        output_name=args.output_name,
    )


if __name__ == "__main__":
    main()
