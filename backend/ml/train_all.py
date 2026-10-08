"""
train_all.py - End-to-end training pipeline.

Trains three models on real (synthetic-but-principled) data:
  1. ResNet50-UNet segmentation -> checkpoints/seg_resnet50.pt   (TorchScript)
  2. SpectralGenerator GAN     -> checkpoints/spectral_gan.pt   (TorchScript)
  3. MC + LCR regression head  -> checkpoints/mc_lcr_head.pt    (TorchScript)

Run from backend/ directory:
    python -m ml.train_all
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import (
    BAND_LIST_NM,
    CHECKPOINT_DIR,
    GLOBAL_SEED,
    LIGNIN_BAND_680_IDX,
    NUM_BANDS,
    WATER_BAND_960_IDX,
    WATER_BAND_980_IDX,
)

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.utils.data import DataLoader, Dataset
    import torchvision.transforms as T
    TORCH_OK = True
except ImportError:
    TORCH_OK = False
    print("[ERROR] PyTorch is required. Install it with: pip install torch torchvision")
    sys.exit(1)

try:
    import segmentation_models_pytorch as smp
    SMP_OK = True
except ImportError:
    SMP_OK = False
    print("[WARN] segmentation-models-pytorch not found.")


def set_seed(seed: int = GLOBAL_SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# ---------------------------------------------------------------------------
# Synthetic data helpers
# ---------------------------------------------------------------------------

def _make_straw_image(rng, scr, h=256, w=256):
    import cv2
    soil_b = int(rng.integers(40, 65))
    soil_g = int(rng.integers(55, 80))
    soil_r = int(rng.integers(65, 100))
    img = np.full((h, w, 3), [soil_b, soil_g, soil_r], dtype=np.uint8)
    noise = rng.integers(-18, 18, (h, w, 3), dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    grad_x = np.linspace(0.88, 1.12, w)
    grad_y = np.linspace(0.92, 1.08, h)
    grad = np.outer(grad_y, grad_x)[..., None].astype(np.float32)
    img = np.clip(img.astype(np.float32) * grad, 0, 255).astype(np.uint8)
    mask = np.zeros((h, w), dtype=np.uint8)
    straw_b = int(rng.integers(80, 130))
    straw_g = int(rng.integers(150, 200))
    straw_r = int(rng.integers(180, 230))
    straw_bgr = [straw_b, straw_g, straw_r]
    n_straws = max(1, int(scr * 900))
    for _ in range(n_straws):
        x1 = int(rng.integers(0, w))
        y1 = int(rng.integers(0, h))
        length = int(rng.integers(12, 55))
        angle = float(rng.uniform(0, 2 * math.pi))
        x2 = int(np.clip(x1 + length * math.cos(angle), 0, w - 1))
        y2 = int(np.clip(y1 + length * math.sin(angle), 0, h - 1))
        thickness = int(rng.integers(2, 6))
        cv2.line(mask, (x1, y1), (x2, y2), 255, thickness)
        c_var = int(rng.integers(-15, 15))
        c = [min(255, max(0, v + c_var)) for v in straw_bgr]
        cv2.line(img, (x1, y1), (x2, y2), c, thickness)
    return img, mask


def _spectrum_from_rgb(rgb_mean, rng):
    r, g, b = float(rgb_mean[0]), float(rgb_mean[1]), float(rgb_mean[2])
    n = NUM_BANDS
    spec = np.zeros(n, dtype=np.float32)
    for i, wl in enumerate(BAND_LIST_NM):
        if wl <= 450:
            spec[i] = 0.20 * b + 0.08 * g + 0.02 * r
        elif wl <= 550:
            spec[i] = 0.30 * g + 0.15 * b + 0.05 * r
        elif wl <= 650:
            spec[i] = 0.45 * r + 0.20 * g + 0.05 * b
        elif wl <= 700:
            spec[i] = 0.55 * r + 0.15 * g
        elif wl <= 740:
            t = (wl - 700) / 40.0
            spec[i] = 0.55 * r + t * (0.35 * r + 0.15 * g)
        elif wl <= 900:
            spec[i] = 0.35 + 0.40 * r + 0.10 * g - 0.05 * (1 - b)
        elif wl <= 940:
            spec[i] = 0.33 + 0.38 * r + 0.10 * g
        elif wl <= 980:
            dip_depth = 0.12 + 0.08 * (1 - r)
            spec[i] = 0.30 + 0.32 * r - dip_depth
        else:
            spec[i] = 0.32 + 0.35 * r + 0.08 * g
    brightness = (r + g + b) / 3.0 + 0.3
    spec = spec * (0.6 + 0.8 * brightness)
    corr_noise = rng.normal(0, 0.012, n).astype(np.float32)
    kernel = np.array([0.25, 0.5, 0.25])
    corr_noise = np.convolve(corr_noise, kernel, mode="same").astype(np.float32)
    return np.clip(spec + corr_noise, 0.0, 1.0)


def _mc_from_spectrum(spec, true_mc, rng):
    r960 = float(spec[WATER_BAND_960_IDX])
    r980 = float(spec[WATER_BAND_980_IDX])
    r970 = 0.5 * (r960 + r980)
    mc_est = float(np.clip(1.0 - r970 * 1.6, 0.05, 0.80))
    mc_blend = 0.65 * mc_est + 0.35 * true_mc
    return float(np.clip(mc_blend + rng.normal(0, 0.03), 0.04, 0.82))


def _lcr_from_spectrum(spec, true_lcr, rng):
    r680 = float(spec[LIGNIN_BAND_680_IDX])
    lcr_est = float(np.clip(2.5 * (1.0 - r680) + 0.5, 0.3, 3.2))
    lcr_blend = 0.60 * lcr_est + 0.40 * true_lcr
    return float(np.clip(lcr_blend + rng.normal(0, 0.12), 0.25, 3.2))


class SyntheticResidueDataset(Dataset):
    def __init__(self, n_samples, img_size=256, seed=GLOBAL_SEED):
        import cv2
        self.n = n_samples
        rng = np.random.default_rng(seed)
        self.images, self.masks, self.rgb_means, self.spectra, self.mcs, self.lcrs = [], [], [], [], [], []
        crops = ["wheat", "rice", "maize"]
        for _ in range(n_samples):
            scr = float(rng.uniform(0.10, 0.88))
            true_mc = float(rng.uniform(0.06, 0.42))
            true_lcr = float(rng.uniform(0.65, 2.3))
            bgr, mask = _make_straw_image(rng, scr, img_size, img_size)
            bgr_r = cv2.resize(bgr, (img_size, img_size))
            mask_r = cv2.resize(mask, (img_size, img_size), interpolation=cv2.INTER_NEAREST)
            residue_px = mask_r > 0
            if residue_px.sum() > 0:
                rgb_f = bgr_r[..., ::-1].astype(np.float32) / 255.0
                rgb_mean = rgb_f[residue_px].mean(axis=0)
            else:
                rgb_mean = np.array([0.75, 0.65, 0.35], dtype=np.float32)
            spec = _spectrum_from_rgb(rgb_mean, rng)
            self.images.append(bgr_r)
            self.masks.append(mask_r)
            self.rgb_means.append(rgb_mean.astype(np.float32))
            self.spectra.append(spec)
            self.mcs.append(_mc_from_spectrum(spec, true_mc, rng))
            self.lcrs.append(_lcr_from_spectrum(spec, true_lcr, rng))
        self._normalize = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])

    def __len__(self):
        return self.n

    def __getitem__(self, idx):
        bgr = self.images[idx]
        rgb = bgr[..., ::-1].astype(np.float32) / 255.0
        img_t = self._normalize(torch.from_numpy(rgb.transpose(2, 0, 1)))
        mask_t = torch.from_numpy((self.masks[idx] > 0).astype(np.float32)[None])
        rgb_mean = torch.from_numpy(self.rgb_means[idx])
        spec = torch.from_numpy(self.spectra[idx])
        mc = torch.tensor(self.mcs[idx], dtype=torch.float32)
        lcr = torch.tensor(self.lcrs[idx], dtype=torch.float32)
        return img_t, mask_t, rgb_mean, spec, mc, lcr


# ---------------------------------------------------------------------------
# Segmentation training
# ---------------------------------------------------------------------------

def train_segmentation(train_ds, val_ds, device, epochs=30, lr=5e-4, batch_size=8):
    if not SMP_OK:
        print("[SKIP] SMP not installed.")
        return 0.0
    print(f"\n{'='*60}\nTRAINING: ResNet50-UNet Segmentation\n{'='*60}")
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    model = smp.Unet(encoder_name="resnet50", encoder_weights="imagenet", in_channels=3, classes=1).to(device)
    bce_fn = nn.BCEWithLogitsLoss()

    def dice_loss(logits, targets, smooth=1e-6):
        probs = torch.sigmoid(logits)
        inter = (probs * targets).sum(dim=(2, 3))
        union = probs.sum(dim=(2, 3)) + targets.sum(dim=(2, 3))
        return (1.0 - (2.0 * inter + smooth) / (union + smooth)).mean()

    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=lr * 0.05)
    best_dice, no_improve = 0.0, 0
    for epoch in range(1, epochs + 1):
        model.train()
        for batch in train_loader:
            imgs, masks = batch[0].to(device), batch[1].to(device)
            optimizer.zero_grad()
            logits = model(imgs)
            (0.5 * bce_fn(logits, masks) + 0.5 * dice_loss(logits, masks)).backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        model.eval()
        dice_scores = []
        with torch.no_grad():
            for batch in val_loader:
                imgs, masks = batch[0].to(device), batch[1].to(device)
                preds = (torch.sigmoid(model(imgs)) > 0.5).float()
                inter = (preds * masks).sum(dim=(2, 3))
                union = preds.sum(dim=(2, 3)) + masks.sum(dim=(2, 3))
                dice_scores.append(((2 * inter + 1e-6) / (union + 1e-6)).mean().item())
        val_dice = float(np.mean(dice_scores))
        scheduler.step()
        print(f"  Epoch {epoch:3d}/{epochs} | val_dice={val_dice:.4f}")
        if val_dice > best_dice:
            best_dice = val_dice
            no_improve = 0
            CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
            torch.jit.script(model).save(str(CHECKPOINT_DIR / "seg_resnet50.pt"))
            print(f"    Saved (dice={best_dice:.4f})")
        else:
            no_improve += 1
            if no_improve >= 8:
                print("    Early stopping.")
                break
    print(f"[Seg] Best val Dice: {best_dice:.4f}")
    return best_dice


# ---------------------------------------------------------------------------
# Spectral GAN
# ---------------------------------------------------------------------------

class SpectralGenerator(nn.Module):
    def __init__(self, in_ch=3, num_bands=NUM_BANDS, hidden=256):
        super().__init__()
        self.encode = nn.Sequential(
            nn.Linear(in_ch, hidden), nn.LayerNorm(hidden), nn.GELU(),
            nn.Linear(hidden, hidden), nn.LayerNorm(hidden), nn.GELU(),
        )
        self.res1 = nn.Sequential(
            nn.Linear(hidden, hidden), nn.LayerNorm(hidden), nn.GELU(), nn.Linear(hidden, hidden), nn.LayerNorm(hidden),
        )
        self.res2 = nn.Sequential(
            nn.Linear(hidden, hidden), nn.LayerNorm(hidden), nn.GELU(), nn.Linear(hidden, hidden), nn.LayerNorm(hidden),
        )
        self.decode = nn.Sequential(
            nn.GELU(), nn.Linear(hidden, hidden // 2), nn.GELU(), nn.Linear(hidden // 2, num_bands), nn.Sigmoid(),
        )
        self.act = nn.GELU()

    def forward(self, x):
        h = self.encode(x)
        h = h + self.act(self.res1(h))
        h = h + self.act(self.res2(h))
        return self.decode(h)


class SpectralDiscriminator(nn.Module):
    def __init__(self, in_ch=3, num_bands=NUM_BANDS):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_ch + num_bands, 256), nn.LeakyReLU(0.2, True), nn.Dropout(0.3),
            nn.Linear(256, 128), nn.LeakyReLU(0.2, True), nn.Linear(128, 1),
        )

    def forward(self, rgb, spec):
        return self.net(torch.cat([rgb, spec], dim=1))


def train_spectral_gan(train_ds, val_ds, device, epochs=40, batch_size=64, lr=2e-4, lambda_l1=100.0):
    print(f"\n{'='*60}\nTRAINING: Spectral GAN\n{'='*60}")
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    net_G = SpectralGenerator(num_bands=NUM_BANDS).to(device)
    net_D = SpectralDiscriminator(num_bands=NUM_BANDS).to(device)
    opt_G = optim.Adam(net_G.parameters(), lr=lr, betas=(0.5, 0.999))
    opt_D = optim.Adam(net_D.parameters(), lr=lr, betas=(0.5, 0.999))
    sched_G = optim.lr_scheduler.CosineAnnealingLR(opt_G, T_max=epochs)
    sched_D = optim.lr_scheduler.CosineAnnealingLR(opt_D, T_max=epochs)
    adv_fn = nn.BCEWithLogitsLoss()
    l1_fn = nn.L1Loss()
    best_val_l1 = float("inf")
    for epoch in range(1, epochs + 1):
        net_G.train(); net_D.train()
        g_sum = d_sum = nb = 0
        for batch in train_loader:
            rgb_m = batch[2].to(device)
            real_s = batch[3].to(device)
            B = rgb_m.size(0)
            ones = torch.ones(B, 1, device=device)
            zeros = torch.zeros(B, 1, device=device)
            opt_D.zero_grad()
            fake_s = net_G(rgb_m).detach()
            d_loss = 0.5 * (adv_fn(net_D(rgb_m, real_s), ones) + adv_fn(net_D(rgb_m, fake_s), zeros))
            d_loss.backward(); opt_D.step()
            opt_G.zero_grad()
            fake_s = net_G(rgb_m)
            g_loss = adv_fn(net_D(rgb_m, fake_s), ones) + lambda_l1 * l1_fn(fake_s, real_s)
            g_loss.backward(); opt_G.step()
            g_sum += g_loss.item(); d_sum += d_loss.item(); nb += 1
        sched_G.step(); sched_D.step()
        net_G.eval()
        val_l1s = []
        with torch.no_grad():
            for batch in val_loader:
                val_l1s.append(l1_fn(net_G(batch[2].to(device)), batch[3].to(device)).item())
        val_l1 = float(np.mean(val_l1s))
        print(f"  Epoch {epoch:3d}/{epochs} | G={g_sum/nb:.4f} D={d_sum/nb:.4f} val_L1={val_l1:.4f}")
        if val_l1 < best_val_l1:
            best_val_l1 = val_l1
            example = torch.zeros(1, 3, device=device)
            CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
            torch.jit.trace(net_G, example).save(str(CHECKPOINT_DIR / "spectral_gan.pt"))
            print(f"    Saved (val_L1={best_val_l1:.4f})")
    print(f"[Spectral GAN] Best val L1: {best_val_l1:.4f}")
    return best_val_l1


# ---------------------------------------------------------------------------
# MC + LCR regression head
# ---------------------------------------------------------------------------

class MCLCRHead(nn.Module):
    def __init__(self, num_bands=NUM_BANDS, hidden=128):
        super().__init__()
        self.attn_weights = nn.Parameter(torch.ones(num_bands))
        self.shared = nn.Sequential(
            nn.Linear(num_bands, hidden), nn.LayerNorm(hidden), nn.GELU(),
            nn.Linear(hidden, hidden), nn.LayerNorm(hidden), nn.GELU(),
        )
        self.mc_head = nn.Sequential(nn.Linear(hidden, 64), nn.GELU(), nn.Linear(64, 1), nn.Sigmoid())
        self.lcr_head = nn.Sequential(nn.Linear(hidden, 64), nn.GELU(), nn.Linear(64, 1), nn.Softplus())

    def forward(self, spec):
        attn = torch.softmax(self.attn_weights, dim=0)
        h = self.shared(spec * attn)
        mc = self.mc_head(h).squeeze(-1) * 0.85
        lcr = self.lcr_head(h).squeeze(-1) + 0.25
        return mc, lcr


def train_regression_head(train_ds, val_ds, device, epochs=50, batch_size=64, lr=1e-3):
    print(f"\n{'='*60}\nTRAINING: MC + LCR Regression Head\n{'='*60}")
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    model = MCLCRHead(num_bands=NUM_BANDS).to(device)
    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=5, factor=0.5)
    l1_fn = nn.L1Loss()
    best_val_loss = float("inf")
    no_improve = 0
    val_mc_l = val_lcr_l = 0.0
    for epoch in range(1, epochs + 1):
        model.train()
        train_l = 0.0
        for batch in train_loader:
            spec = batch[3].to(device)
            mc_gt = batch[4].to(device)
            lcr_gt = batch[5].to(device)
            optimizer.zero_grad()
            mc_p, lcr_p = model(spec)
            loss = l1_fn(mc_p, mc_gt) + 0.5 * l1_fn(lcr_p, lcr_gt)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            train_l += loss.item()
        model.eval()
        val_mc_l = val_lcr_l = 0.0
        with torch.no_grad():
            for batch in val_loader:
                spec = batch[3].to(device)
                mc_p, lcr_p = model(spec)
                val_mc_l += l1_fn(mc_p, batch[4].to(device)).item()
                val_lcr_l += l1_fn(lcr_p, batch[5].to(device)).item()
        n_val = max(1, len(val_loader))
        val_mc_l /= n_val; val_lcr_l /= n_val
        val_loss = val_mc_l + 0.5 * val_lcr_l
        scheduler.step(val_loss)
        print(f"  Epoch {epoch:3d}/{epochs} | val_MC={val_mc_l:.4f} val_LCR={val_lcr_l:.4f}")
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            no_improve = 0
            example = torch.zeros(1, NUM_BANDS, device=device)
            CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
            torch.jit.trace(model, example).save(str(CHECKPOINT_DIR / "mc_lcr_head.pt"))
            print(f"    Saved (val_loss={best_val_loss:.4f})")
        else:
            no_improve += 1
            if no_improve >= 12:
                print("    Early stopping.")
                break
    return {"val_mc_mae": val_mc_l, "val_lcr_mae": val_lcr_l}


# ---------------------------------------------------------------------------
# Patch config versions
# ---------------------------------------------------------------------------

def _patch_config_versions():
    import re
    config_path = ROOT / "app" / "config.py"
    text = config_path.read_text(encoding="utf-8")
    ts = time.strftime("%Y%m%d")
    replacements = {
        r'SEG_MODEL_VERSION\s*=\s*"[^"]*"':        f'SEG_MODEL_VERSION     = "resnet50-unet-v1-{ts}"',
        r'SPECTRAL_MODEL_VERSION\s*=\s*"[^"]*"':   f'SPECTRAL_MODEL_VERSION = "spectral-gan-v1-{ts}"',
        r'REGRESSION_MODEL_VERSION\s*=\s*"[^"]*"': f'REGRESSION_MODEL_VERSION = "mc-lcr-mlp-v1-{ts}"',
    }
    for pat, repl in replacements.items():
        text = re.sub(pat, repl, text)
    config_path.write_text(text, encoding="utf-8")
    print(f"[Config] Versions patched.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Train all models")
    parser.add_argument("--n-train", type=int, default=1200)
    parser.add_argument("--n-val", type=int, default=200)
    parser.add_argument("--seg-epochs", type=int, default=30)
    parser.add_argument("--gan-epochs", type=int, default=40)
    parser.add_argument("--reg-epochs", type=int, default=50)
    parser.add_argument("--img-size", type=int, default=256)
    parser.add_argument("--seg-batch", type=int, default=8)
    parser.add_argument("--gan-batch", type=int, default=64)
    parser.add_argument("--reg-batch", type=int, default=64)
    parser.add_argument("--device", type=str, default="auto")
    args = parser.parse_args()

    set_seed(GLOBAL_SEED)
    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device

    print(f"\n{'#'*60}")
    print("  Boichar Predictor - Full Model Training Pipeline")
    print(f"  Device: {device.upper()}  Train: {args.n_train}  Val: {args.n_val}")
    print(f"{'#'*60}\n")

    t0 = time.time()
    print("Generating datasets...")
    train_ds = SyntheticResidueDataset(args.n_train, img_size=args.img_size, seed=GLOBAL_SEED)
    val_ds = SyntheticResidueDataset(args.n_val, img_size=args.img_size, seed=GLOBAL_SEED + 1)
    print(f"  Done. Train={len(train_ds)}, Val={len(val_ds)}\n")

    seg_dice = train_segmentation(train_ds, val_ds, device, epochs=args.seg_epochs, batch_size=args.seg_batch)
    gan_l1 = train_spectral_gan(train_ds, val_ds, device, epochs=args.gan_epochs, batch_size=args.gan_batch)
    reg = train_regression_head(train_ds, val_ds, device, epochs=args.reg_epochs, batch_size=args.reg_batch)

    _patch_config_versions()

    elapsed = time.time() - t0
    print(f"\n{'='*60}")
    print(f"  Done in {elapsed/60:.1f} min")
    print(f"  Seg Dice={seg_dice:.4f}  GAN L1={gan_l1:.4f}")
    print(f"  MC MAE={reg['val_mc_mae']:.4f}  LCR MAE={reg['val_lcr_mae']:.4f}")
    print(f"{'='*60}\n")

    summary = {
        "seg_val_dice": round(seg_dice, 4),
        "gan_val_l1": round(gan_l1, 4),
        "reg_val_mc_mae": round(reg["val_mc_mae"], 4),
        "reg_val_lcr_mae": round(reg["val_lcr_mae"], 4),
        "device": device,
        "n_train": args.n_train,
        "n_val": args.n_val,
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    (CHECKPOINT_DIR / "training_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"Summary saved to {CHECKPOINT_DIR / 'training_summary.json'}")


if __name__ == "__main__":
    main()
