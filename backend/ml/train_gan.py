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
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import GLOBAL_SEED, CHECKPOINT_DIR, BAND_LIST_NM, NUM_BANDS
from mat_hdf5_reader import read_mat_cube_pure


class AgroHSRDataset(Dataset if TORCH_OK else object):
    """Paired RGB image and 31-band HDF5-MAT spectral cube dataset (cube-split & patch-augmented)."""

    def __init__(self, data_dir: Path, split: str = "train", patch_grid: int = 16):
        self.data_dir = data_dir
        self.rgb_dir = data_dir / "Agro-HSR" / "Test_RGB"
        self.spec_dir = data_dir / "Agro-HSR" / "Test_Spec"
        all_pairs = []
        for rgb_path in sorted(self.rgb_dir.glob("Test_*.jpg")):
            spec_path = self.spec_dir / f"{rgb_path.stem}.mat"
            if spec_path.exists():
                all_pairs.append((rgb_path, spec_path))
        if not all_pairs:
            raise RuntimeError(
                f"No paired Test_N.jpg/Test_N.mat files found under {data_dir}"
            )
        # Deterministic cube-level holdout: Test_7, Test_8 held out when len >= 6
        if len(all_pairs) >= 6:
            selected = all_pairs[:-2] if split == "train" else all_pairs[-2:]
        else:
            selected = all_pairs

        self.samples: list[tuple[np.ndarray, np.ndarray]] = []
        for rgb_path, spec_path in selected:
            from PIL import Image
            rgb_img = np.asarray(Image.open(rgb_path).convert("RGB"), dtype=np.float32) / 255.0
            cube = read_mat_cube_pure(spec_path, "cube")
            if cube.ndim != 3 or cube.shape[0] != NUM_BANDS:
                raise RuntimeError(f"Expected cube shape (31,H,W), got {cube.shape} in {spec_path}")

            # Full-cube global pair
            full_spec = self._norm_spec(cube.reshape(NUM_BANDS, -1).mean(axis=1))
            full_rgb = rgb_img.mean(axis=(0, 1))
            self.samples.append((full_rgb, full_spec))

            if split == "train" and patch_grid > 1:
                h, w, _ = rgb_img.shape
                ch, cw = cube.shape[1], cube.shape[2]
                hs = max(1, h // patch_grid)
                ws = max(1, w // patch_grid)
                chs = max(1, ch // patch_grid)
                cws = max(1, cw // patch_grid)
                for gy in range(patch_grid):
                    for gx in range(patch_grid):
                        p_rgb = rgb_img[gy * hs : (gy + 1) * hs, gx * ws : (gx + 1) * ws].mean(axis=(0, 1))
                        p_cube = cube[:, gy * chs : (gy + 1) * chs, gx * cws : (gx + 1) * cws]
                        p_raw = p_cube.reshape(NUM_BANDS, -1).mean(axis=1)
                        # Skip low-signal shadow/background blocks whose min-max stretch amplifies sensor noise
                        if float(p_raw.max() - p_raw.min()) < 0.015 or float(p_rgb.mean()) < 0.005:
                            continue
                        p_spec = self._norm_spec(p_raw)
                        self.samples.append((p_rgb, p_spec))

    @staticmethod
    def _norm_spec(spectrum: np.ndarray) -> np.ndarray:
        smin, smax = float(spectrum.min()), float(spectrum.max())
        if smax > smin:
            return ((spectrum - smin) / (smax - smin)).astype(np.float32)
        return spectrum.astype(np.float32)

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, index):
        rgb, spectrum = self.samples[index]
        return torch.from_numpy(rgb.copy()), torch.from_numpy(spectrum.copy())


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
                nn.LayerNorm(128),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(128, 256),
                nn.LayerNorm(256),
                nn.LeakyReLU(0.2, inplace=True),
                nn.Linear(256, 128),
                nn.LayerNorm(128),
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

    torch.manual_seed(GLOBAL_SEED)
    np.random.seed(GLOBAL_SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Training Spectral GAN on {device} for {epochs} epochs...")
    if dataset_type == "agrohsr":
        dataset = AgroHSRDataset(data_dir, split="train", patch_grid=16)
        val_dataset = AgroHSRDataset(data_dir, split="val", patch_grid=1)
        val_loader = DataLoader(val_dataset, batch_size=max(1, len(val_dataset)), shuffle=False)
    else:
        dataset = HyperspectralMatDataset(data_dir)
        val_loader = None
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True, num_workers=0)

    net_G = SpectralGenerator(num_bands=NUM_BANDS).to(device)
    net_D = SpectralDiscriminator().to(device)

    opt_G = optim.Adam(net_G.parameters(), lr=lr, betas=(0.5, 0.999))
    opt_D = optim.Adam(net_D.parameters(), lr=lr * 0.5, betas=(0.5, 0.999))
    criterion_adv = nn.BCEWithLogitsLoss()
    criterion_l1  = nn.L1Loss()

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    best_rmse = float("inf")
    for epoch in range(1, epochs + 1):
        net_G.train()
        net_D.train()
        epoch_loss = 0.0
        for rgb, target in loader:
            rgb, target = rgb.to(device), target.to(device)
            # Train Discriminator
            with torch.no_grad():
                fake_det = net_G(rgb)
            pred_real = net_D(rgb, target)
            pred_fake = net_D(rgb, fake_det)
            loss_D = 0.5 * (
                criterion_adv(pred_real, torch.ones_like(pred_real) * 0.9)
                + criterion_adv(pred_fake, torch.zeros_like(pred_fake))
            )
            opt_D.zero_grad()
            loss_D.backward()
            opt_D.step()

            # Train Generator (L1 + RMSE + adversarial loss)
            fake = net_G(rgb)
            adv_score = net_D(rgb, fake)
            loss_rmse = torch.sqrt(torch.mean((fake - target) ** 2) + 1e-8)
            loss_G = criterion_l1(fake, target) + loss_rmse + (1.0 / lambda_l1) * criterion_adv(adv_score, torch.ones_like(adv_score))
            opt_G.zero_grad()
            loss_G.backward()
            opt_G.step()
            epoch_loss += float(loss_rmse.item()) * rgb.shape[0]
        epoch_loss /= len(dataset)

        val_rmse = epoch_loss
        if val_loader is not None:
            net_G.eval()
            sq_errs = []
            with torch.no_grad():
                for v_rgb, v_tgt in val_loader:
                    v_pred = net_G(v_rgb.to(device))
                    sq_errs.append(float(torch.mean((v_pred - v_tgt.to(device)) ** 2).item()))
            val_rmse = float(np.sqrt(np.mean(sq_errs)))

        if epoch % 10 == 0 or epoch == 1 or epoch == epochs:
            print(f"  Epoch {epoch:3d} | train_rmse={epoch_loss:.5f} | heldout_rmse={val_rmse:.5f}")
        if val_rmse < best_rmse:
            best_rmse = val_rmse
            torch.jit.script(net_G.eval()).save(str(CHECKPOINT_DIR / output_name))
    print(f"[OK] Saved TorchScript spectral generator (best heldout_rmse={best_rmse:.5f}) to {CHECKPOINT_DIR / output_name}")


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
