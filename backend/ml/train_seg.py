"""
train_seg.py - Training script for the residue segmentation model.

Architecture: U-Net with ImageNet-pretrained ResNet-50 encoder.
Loss: L_seg = 0.5 * BCE + 0.5 * Dice  (gamma = 0.5)
Baselines trained in the same script: MobileNetV2-UNet and Otsu threshold.

NOTE: This script requires actual training data (CropAndWeed or a residue
      dataset). See docs/data_card.md for dataset details and download instructions.
      Without data, the script will exit cleanly with an informative message.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Check dependencies
# ---------------------------------------------------------------------------
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.utils.data import DataLoader
    TORCH_OK = True
except (ImportError, OSError):
    TORCH_OK = False

try:
    import segmentation_models_pytorch as smp
    SMP_OK = True
except (ImportError, OSError):
    SMP_OK = False

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import GLOBAL_SEED, CHECKPOINT_DIR

SEEDS = [42, 123, 999]

if not TORCH_OK:
    raise SystemExit(
        "PyTorch could not be loaded. Install a compatible PyTorch build or run "
        "training in an environment without the Windows DLL application-control restriction."
    )


class VegetationMaskDataset:
    """Loads prepared CropAndWeed image/mask pairs as binary vegetation masks."""
    def __init__(self, split_dir: Path, image_size: int = 256):
        self.image_paths = sorted((split_dir / "images").glob("*"))
        self.mask_dir = split_dir / "masks"
        self.image_size = image_size
        self.image_paths = [
            path for path in self.image_paths
            if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"}
            and (self.mask_dir / f"{path.stem}.png").exists()
        ]
        if not self.image_paths:
            raise RuntimeError(f"No prepared image/mask pairs found in {split_dir}")

    def __len__(self):
        return len(self.image_paths)

    def __getitem__(self, index):
        import cv2
        import torch
        image_path = self.image_paths[index]
        image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        mask = cv2.imread(str(self.mask_dir / f"{image_path.stem}.png"), cv2.IMREAD_GRAYSCALE)
        if image is None or mask is None:
            raise RuntimeError(f"Could not read training pair for {image_path}")
        image = cv2.resize(image, (self.image_size, self.image_size))
        mask = cv2.resize(mask, (self.image_size, self.image_size), interpolation=cv2.INTER_NEAREST)
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        tensor = torch.from_numpy(rgb.transpose(2, 0, 1))
        tensor = (tensor - torch.tensor([0.485, 0.456, 0.406])[:, None, None]) / torch.tensor([0.229, 0.224, 0.225])[:, None, None]
        return tensor, torch.from_numpy((mask > 0).astype(np.float32)[None])


def set_seed(seed: int):
    import random
    random.seed(seed)
    np.random.seed(seed)
    if TORCH_OK:
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)


# ---------------------------------------------------------------------------
# Loss
# ---------------------------------------------------------------------------

class CombinedLoss(nn.Module):
    """L_seg = gamma * BCE + (1 - gamma) * Tversky(alpha, beta)."""
    def __init__(self, gamma: float = 0.45, alpha: float = 0.55, beta: float = 0.45):
        super().__init__()
        self.gamma = gamma
        self.alpha = alpha
        self.beta  = beta
        self.bce   = nn.BCEWithLogitsLoss()

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        bce_loss  = self.bce(logits, targets.float())
        probs     = torch.sigmoid(logits)
        smooth    = 1e-6
        tp        = (probs * targets).sum(dim=(2, 3))
        fp        = (probs * (1.0 - targets)).sum(dim=(2, 3))
        fn        = ((1.0 - probs) * targets).sum(dim=(2, 3))
        tversky   = 1.0 - (tp + smooth) / (tp + self.alpha * fp + self.beta * fn + smooth)
        return self.gamma * bce_loss + (1.0 - self.gamma) * tversky.mean()


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def compute_dice_miou(preds: np.ndarray, targets: np.ndarray) -> tuple[float, float]:
    """Compute binary Dice and mIoU. Both arrays are binary (0/1)."""
    smooth = 1e-6
    inter  = (preds * targets).sum()
    dice   = (2 * inter + smooth) / (preds.sum() + targets.sum() + smooth)
    union  = (preds | targets).sum()
    iou    = (inter + smooth) / (union + smooth)
    bg_inter = ((1 - preds) * (1 - targets)).sum()
    bg_union = ((1 - preds) | (1 - targets)).sum()
    bg_iou   = (bg_inter + smooth) / (bg_union + smooth)
    miou     = (iou + bg_iou) / 2.0
    return float(dice), float(miou)


# ---------------------------------------------------------------------------
# Otsu baseline
# ---------------------------------------------------------------------------

def otsu_evaluate(val_loader) -> tuple[float, float]:
    """Compute Dice/mIoU for Otsu thresholding on the G channel."""
    import cv2
    all_dice, all_miou = [], []
    for images, masks in val_loader:
        for img, mask in zip(images, masks):
            np_img  = (img.numpy().transpose(1, 2, 0) * 255).astype(np.uint8)
            gray    = cv2.cvtColor(np_img, cv2.COLOR_RGB2GRAY)
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU)
            pred    = (thresh > 0).astype(np.int32)
            tgt     = (mask.numpy() > 0).astype(np.int32)
            d, m    = compute_dice_miou(pred, tgt)
            all_dice.append(d); all_miou.append(m)
    return float(np.mean(all_dice)), float(np.mean(all_miou))


# ---------------------------------------------------------------------------
# Training loop
# ---------------------------------------------------------------------------

def train_one_model(encoder: str, seed: int, num_epochs: int, lr: float,
                    train_loader, val_loader, device: str, out_dir: Path,
                    resume_jit: Path | None = None, freeze_encoder: bool = False):
    """Train or fine-tune a U-Net variant and return best val Dice."""
    if not (TORCH_OK and SMP_OK):
        print(f"  [SKIP] PyTorch or SMP not available.")
        return 0.0

    set_seed(seed)
    model = smp.Unet(
        encoder_name=encoder,
        encoder_weights=None if resume_jit else "imagenet",
        in_channels=3,
        classes=1,
    ).to(device)

    if resume_jit is not None and resume_jit.exists():
        jit_m = torch.jit.load(str(resume_jit), map_location=device)
        model.load_state_dict(jit_m.state_dict(), strict=True)
        print(f"    Loaded warm-start weights from {resume_jit.name}", flush=True)

    if freeze_encoder:
        for p in model.encoder.parameters():
            p.requires_grad = False
        trainable_params = [p for p in model.parameters() if p.requires_grad]
    else:
        trainable_params = list(model.parameters())

    loss_fn = CombinedLoss(gamma=0.45, alpha=0.58, beta=0.42) if freeze_encoder else CombinedLoss()
    optim_  = optim.Adam(trainable_params, lr=lr)
    scaler  = torch.cuda.amp.GradScaler() if device != "cpu" else None

    best_dice = 0.0
    patience  = 10
    no_improve = 0

    for epoch in range(1, num_epochs + 1):
        model.train()
        if freeze_encoder:
            model.encoder.eval()
        for images, masks in train_loader:
            images, masks = images.to(device), masks.to(device)
            optim_.zero_grad()
            if scaler:
                with torch.cuda.amp.autocast():
                    logits = model(images)
                    loss   = loss_fn(logits, masks)
                scaler.scale(loss).backward()
                scaler.step(optim_)
                scaler.update()
            else:
                logits = model(images)
                loss   = loss_fn(logits, masks)
                loss.backward()
                optim_.step()

        # Validation
        model.eval()
        dice_scores = []
        with torch.no_grad():
            for images, masks in val_loader:
                images, masks = images.to(device), masks.to(device)
                logits = model(images)
                preds  = (torch.sigmoid(logits) > 0.5).cpu().numpy().astype(np.int32)
                tgts   = masks.cpu().numpy().astype(np.int32)
                for p, t in zip(preds, tgts):
                    d, _ = compute_dice_miou(p[0], t[0])
                    dice_scores.append(d)
        val_dice = float(np.mean(dice_scores))
        print(f"    Epoch {epoch:3d} | val_dice={val_dice:.4f}")

        if val_dice > best_dice:
            best_dice = val_dice
            no_improve = 0
            torch.jit.script(model).save(str(out_dir / f"seg_{encoder.replace('-','_')}_seed{seed}.pt"))
        else:
            no_improve += 1
            if no_improve >= patience:
                print(f"    Early stopping at epoch {epoch}.")
                break

    return best_dice


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Train segmentation models.")
    parser.add_argument("--data-dir",   default=str(ROOT.parent / "data" / "processed"))
    parser.add_argument("--epochs",     type=int, default=50)
    parser.add_argument("--lr",         type=float, default=1e-4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--image-size", type=int, default=256)
    parser.add_argument("--encoder", choices=["resnet50", "mobilenet_v2"], default="resnet50")
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    parser.add_argument("--resume-jit", type=Path, default=None)
    parser.add_argument("--freeze-encoder", action="store_true")
    args = parser.parse_args()

    data_path = Path(args.data_dir)
    if not (data_path / "train").exists():
        print(
            f"[WARN] Training data not found at {data_path}/train.\n"
            "Download CropAndWeed (or a residue dataset) and run the data loader first.\n"
            "See docs/data_card.md for instructions.\n"
            "Exiting without training."
        )
        sys.exit(0)

    device = "cuda" if (TORCH_OK and torch.cuda.is_available()) else "cpu"
    print(f"Device: {device}")
    CHECKPOINT_DIR.mkdir(exist_ok=True)

    results = {}

    from torch.utils.data import DataLoader
    train_ds = VegetationMaskDataset(data_path / "train", args.image_size)
    val_ds = VegetationMaskDataset(data_path / "val", args.image_size)
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)

    for encoder in [args.encoder]:
        results[encoder] = []
        for seed in args.seeds:
            print(f"\n=== {encoder}, seed={seed} ===", flush=True)
            dice = train_one_model(encoder, seed, args.epochs, args.lr,
                                   train_loader, val_loader, device, CHECKPOINT_DIR,
                                   resume_jit=args.resume_jit, freeze_encoder=args.freeze_encoder)
            results[encoder].append(dice)
        print(f"{encoder}: mean Dice = {np.mean(results[encoder]):.4f} ± {np.std(results[encoder]):.4f}")
        if encoder == "resnet50":
            best_path = CHECKPOINT_DIR / f"seg_{encoder}_seed{args.seeds[0]}.pt"
            target_path = CHECKPOINT_DIR / "seg_resnet50.pt"
            if best_path.exists():
                best_path.replace(target_path)

    # Save results
    out_path = ROOT.parent / "docs" / "seg_results_raw.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {out_path}")


if __name__ == "__main__":
    main()
