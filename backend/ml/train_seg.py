"""
train_seg.py - Fast, augmented ResNet-50 U-Net fine-tuning for multi-crop residue segmentation.

Fixes previous domain collapse where seg_resnet50.pt overfit to round hay bales (straw_rtpbz)
and missed open-field straw / wheat / paddy / sugarcane / corn residue:
  - Uses balanced stratified WeightedRandomSampler across agriculture_waste (Wheat Straw,
    Paddy Straw, Corn Cobs, Rice Husk, SugarCane), crop_residue field stubble, negatives, and straw_rtpbz.
  - Strong geometric + photometric augmentations + procedural straw texture mixing.
  - Fine-tunes ResNet-50 layer4 + U-Net decoder with CosineAnnealingLR and AdamW from local weights.
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.utils.data import DataLoader, WeightedRandomSampler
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

from app.config import CHECKPOINT_DIR

if not TORCH_OK:
    raise SystemExit("PyTorch could not be loaded.")

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def _synthesize_procedural_straw(size: int = 256) -> tuple[np.ndarray, np.ndarray]:
    """Generate diverse randomized straw/stubble over soil (or dense straw mat) training sample."""
    bgr = np.zeros((size, size, 3), dtype=np.uint8)
    mask = np.zeros((size, size), dtype=np.uint8)

    if random.random() < 0.25:
        base_color = (
            random.randint(25, 55),
            random.randint(70, 125),
            random.randint(30, 60),
        )
    else:
        b = random.randint(28, 72)
        g = b + random.randint(10, 28)
        r = g + random.randint(12, 32)
        base_color = (b, min(255, g), min(255, r))
    bgr[:, :] = base_color

    noise = np.random.randint(-14, 15, (size, size, 3), dtype=np.int16)
    bgr = np.clip(bgr.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # 20% negative foliage / bare soil / stone clutter scenes (zero residue mask)
    if random.random() < 0.20:
        for _ in range(random.randint(15, 45)):
            cx, cy = random.randint(0, size - 1), random.randint(0, size - 1)
            rad = random.randint(4, 18)
            col = (
                random.randint(25, 85),
                random.randint(75, 165),
                random.randint(30, 120),
            )
            cv2.circle(bgr, (cx, cy), rad, col, -1)
        return bgr, mask

    dense_mat = random.random() < 0.35
    num_fibers = random.randint(260, 520) if dense_mat else random.randint(50, 220)
    for _ in range(num_fibers):
        x1 = random.randint(-20, size + 20)
        y1 = random.randint(-20, size + 20)
        ang = random.uniform(0, 2 * np.pi)
        ln = random.uniform(20, 95)
        x2 = int(x1 + np.cos(ang) * ln)
        y2 = int(y1 + np.sin(ang) * ln)
        thickness = random.randint(2, 5)
        s_r = random.randint(175, 238)
        s_g = int(s_r * random.uniform(0.76, 0.92))
        s_b = int(s_g * random.uniform(0.45, 0.72))
        cv2.line(bgr, (x1, y1), (x2, y2), (s_b, s_g, s_r), thickness, lineType=cv2.LINE_AA)
        cv2.line(mask, (x1, y1), (x2, y2), 255, thickness)

    if dense_mat:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=1)
    return bgr, mask


class ResidueSegmentationDataset:
    """Loads residue image/mask pairs with geometric + photometric training augmentations."""

    def __init__(self, split_dir: Path, image_size: int = 256, augment: bool = False):
        self.image_size = image_size
        self.augment = augment
        self.mask_dir = split_dir / "masks"
        self.image_paths = [
            p
            for p in sorted((split_dir / "images").glob("*"))
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"}
            and (self.mask_dir / f"{p.stem}.png").exists()
        ]
        if not self.image_paths:
            raise RuntimeError(f"No prepared image/mask pairs found in {split_dir}")

    def sample_weights(self) -> list[float]:
        weights: list[float] = []
        for p in self.image_paths:
            name = p.stem
            if name.startswith("crop_residue"):
                weights.append(2.8)
            elif name.startswith("agri_waste"):
                weights.append(2.3)
            elif name.startswith("agri_neg"):
                weights.append(2.4)
            else:
                weights.append(0.85)
        return weights

    def __len__(self):
        return len(self.image_paths)

    def _augment_pair(self, bgr: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        h, w = bgr.shape[:2]

        if random.random() < 0.12:
            bgr, mask = _synthesize_procedural_straw(self.image_size)
            h, w = bgr.shape[:2]

        if random.random() < 0.5:
            bgr = cv2.flip(bgr, 1)
            mask = cv2.flip(mask, 1)
        if random.random() < 0.5:
            bgr = cv2.flip(bgr, 0)
            mask = cv2.flip(mask, 0)
        k = random.randint(0, 3)
        if k > 0:
            bgr = np.rot90(bgr, k).copy()
            mask = np.rot90(mask, k).copy()

        if random.random() < 0.55:
            scale = random.uniform(0.55, 0.92)
            ch, cw = max(32, int(h * scale)), max(32, int(w * scale))
            y0 = random.randint(0, max(0, h - ch))
            x0 = random.randint(0, max(0, w - cw))
            bgr = cv2.resize(bgr[y0 : y0 + ch, x0 : x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)
            mask = cv2.resize(mask[y0 : y0 + ch, x0 : x0 + cw], (w, h), interpolation=cv2.INTER_NEAREST)

        if random.random() < 0.75:
            alpha = random.uniform(0.75, 1.30)
            beta = random.uniform(-24, 24)
            bgr = np.clip(bgr.astype(np.float32) * alpha + beta, 0, 255).astype(np.uint8)

            hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.int16)
            hsv[:, :, 0] = (hsv[:, :, 0] + random.randint(-7, 7)) % 180
            hsv[:, :, 1] = np.clip(hsv[:, :, 1] * random.uniform(0.75, 1.25), 0, 255)
            bgr = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

        if random.random() < 0.15:
            bgr = cv2.GaussianBlur(bgr, (3, 3), 0)

        return bgr, mask

    def __getitem__(self, index):
        image_path = self.image_paths[index]
        bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        mask = cv2.imread(str(self.mask_dir / f"{image_path.stem}.png"), cv2.IMREAD_GRAYSCALE)
        if bgr is None or mask is None:
            raise RuntimeError(f"Could not read training pair for {image_path}")

        if bgr.shape[:2] != (self.image_size, self.image_size):
            bgr = cv2.resize(bgr, (self.image_size, self.image_size), interpolation=cv2.INTER_AREA)
            mask = cv2.resize(mask, (self.image_size, self.image_size), interpolation=cv2.INTER_NEAREST)

        if self.augment:
            bgr, mask = self._augment_pair(bgr, mask)

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        norm_rgb = (rgb - IMAGENET_MEAN) / IMAGENET_STD
        tensor = torch.from_numpy(norm_rgb.transpose(2, 0, 1).copy())
        target = torch.from_numpy((mask > 127).astype(np.float32)[None].copy())
        return tensor, target, image_path.stem


def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


class BCEDiceLoss(nn.Module):
    """Balanced BCEWithLogits + per-image Dice loss for sparse and dense residue."""

    def __init__(self, bce_weight: float = 0.45):
        super().__init__()
        self.bce_weight = bce_weight
        self.bce = nn.BCEWithLogitsLoss()

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        bce_loss = self.bce(logits, targets.float())
        probs = torch.sigmoid(logits)
        smooth = 1.0
        inter = (probs * targets).sum(dim=(1, 2, 3))
        denom = probs.sum(dim=(1, 2, 3)) + targets.sum(dim=(1, 2, 3))
        dice_loss = 1.0 - (2.0 * inter + smooth) / (denom + smooth)
        return self.bce_weight * bce_loss + (1.0 - self.bce_weight) * dice_loss.mean()


def compute_dice_iou(preds: np.ndarray, targets: np.ndarray) -> tuple[float, float]:
    smooth = 1e-6
    inter = int((preds & targets).sum())
    union = int((preds | targets).sum())
    dice = (2.0 * inter + smooth) / (int(preds.sum()) + int(targets.sum()) + smooth)
    iou = (inter + smooth) / (union + smooth)
    return float(dice), float(iou)


def train_and_save(
    data_dir: Path,
    epochs: int = 5,
    batch_size: int = 8,
    samples_per_epoch: int = 240,
    image_size: int = 256,
    lr: float = 3.0e-4,
    seed: int = 42,
    resume_jit: Path | None = None,
) -> float:
    if not (TORCH_OK and SMP_OK):
        raise RuntimeError("PyTorch or segmentation_models_pytorch missing.")

    cv2.setNumThreads(0)
    torch.set_num_threads(8)
    set_seed(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device} | Torch threads: {torch.get_num_threads()}", flush=True)

    train_ds = ResidueSegmentationDataset(data_dir / "train", image_size=image_size, augment=True)
    val_ds = ResidueSegmentationDataset(data_dir / "val", image_size=image_size, augment=False)

    sampler = WeightedRandomSampler(
        weights=train_ds.sample_weights(),
        num_samples=min(samples_per_epoch, len(train_ds)),
        replacement=True,
    )
    train_loader = DataLoader(train_ds, batch_size=batch_size, sampler=sampler, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    print(
        f"Train pool: {len(train_ds)} (samples/epoch={min(samples_per_epoch, len(train_ds))}) | Val: {len(val_ds)}",
        flush=True,
    )

    use_local = resume_jit is not None and resume_jit.exists()
    model = smp.Unet(
        encoder_name="resnet50",
        encoder_weights=None if use_local else "imagenet",
        in_channels=3,
        classes=1,
    ).to(device)

    if use_local:
        jit_m = torch.jit.load(str(resume_jit), map_location=device)
        model.load_state_dict(jit_m.state_dict(), strict=True)
        print(f"Loaded local ResNet-50 U-Net warm start from {resume_jit}", flush=True)

    # Fine-tune layer4 + full decoder (optimal speed + representation adaptation on CPU)
    encoder_ft_params = []
    for name, p in model.encoder.named_parameters():
        if name.startswith("layer4"):
            p.requires_grad = True
            encoder_ft_params.append(p)
        else:
            p.requires_grad = False

    decoder_params = list(model.decoder.parameters()) + list(model.segmentation_head.parameters())
    for p in decoder_params:
        p.requires_grad = True

    optimizer = optim.AdamW(
        [
            {"params": decoder_params, "lr": lr},
            {"params": encoder_ft_params, "lr": lr * 0.35},
        ],
        weight_decay=1e-4,
    )
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs), eta_min=2e-5)
    loss_fn = BCEDiceLoss(bce_weight=0.45)

    def _eval_val() -> tuple[float, float, float, float, float]:
        model.eval()
        val_dices, val_ious, aw_dices, neg_dices = [], [], [], []
        with torch.no_grad():
            for images, masks, stems in val_loader:
                images = images.to(device)
                logits = model(images)
                preds = (torch.sigmoid(logits) > 0.5).cpu().numpy().astype(np.uint8)
                tgts = (masks.numpy() > 0.5).astype(np.uint8)
                for p, t, st in zip(preds, tgts, stems):
                    d, iou = compute_dice_iou(p[0], t[0])
                    val_dices.append(d)
                    val_ious.append(iou)
                    if st.startswith("agri_waste"):
                        aw_dices.append(d)
                    elif st.startswith("agri_neg"):
                        neg_dices.append(d)
        mean_dice = float(np.mean(val_dices))
        mean_iou = float(np.mean(val_ious))
        aw_dice = float(np.mean(aw_dices)) if aw_dices else mean_dice
        neg_dice = float(np.mean(neg_dices)) if neg_dices else mean_dice
        score = 0.45 * mean_dice + 0.40 * aw_dice + 0.15 * neg_dice
        return score, mean_dice, mean_iou, aw_dice, neg_dice

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    target_path = CHECKPOINT_DIR / "seg_resnet50.pt"
    if use_local:
        best_dice, b_dice, b_iou, b_aw, b_neg = _eval_val()
        print(
            f"  Baseline    | val_dice={b_dice:.4f} | val_iou={b_iou:.4f} | agri_waste_dice={b_aw:.4f} | neg_spec={b_neg:.4f} (combined={best_dice:.4f})",
            flush=True,
        )
    else:
        best_dice = -1.0

    for epoch in range(1, epochs + 1):
        t_ep = time.perf_counter()
        model.train()
        for name, mod in model.encoder.named_modules():
            if not name.startswith("layer4") and isinstance(mod, nn.BatchNorm2d):
                mod.eval()

        train_losses = []
        for step_idx, (images, masks, _) in enumerate(train_loader, 1):
            images, masks = images.to(device), masks.to(device)
            optimizer.zero_grad()
            logits = model(images)
            loss = loss_fn(logits, masks)
            loss.backward()
            optimizer.step()
            train_losses.append(float(loss.item()))
            if step_idx % 10 == 0 or step_idx == len(train_loader):
                print(
                    f"  Epoch {epoch}/{epochs} step {step_idx}/{len(train_loader)} loss={train_losses[-1]:.4f}",
                    flush=True,
                )

        scheduler.step()

        score, mean_dice, mean_iou, aw_dice, neg_dice = _eval_val()
        mean_loss = float(np.mean(train_losses))
        dt = time.perf_counter() - t_ep
        print(
            f"  Epoch {epoch:2d}/{epochs} | loss={mean_loss:.4f} | val_dice={mean_dice:.4f} | val_iou={mean_iou:.4f} | agri_waste_dice={aw_dice:.4f} | neg_spec={neg_dice:.4f} ({dt:.1f}s)",
            flush=True,
        )

        # Save strictly when warm-start or prior best combined score improves
        if score > best_dice:
            best_dice = score
            scripted = torch.jit.script(model.cpu())
            scripted.save(str(target_path))
            model.to(device)
            print(f"    -> Saved improved checkpoint to {target_path} (combined={score:.4f})", flush=True)

    return best_dice


def main():
    parser = argparse.ArgumentParser(description="Train multi-crop ResNet-50 U-Net residue segmentation model.")
    parser.add_argument("--data-dir", default=str(ROOT / "data" / "residue_seg"))
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--samples-per-epoch", type=int, default=240)
    parser.add_argument("--lr", type=float, default=3.0e-4)
    parser.add_argument("--image-size", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume-jit", type=Path, default=CHECKPOINT_DIR / "seg_resnet50.pt")
    args = parser.parse_args()

    best = train_and_save(
        Path(args.data_dir),
        epochs=args.epochs,
        batch_size=args.batch_size,
        samples_per_epoch=args.samples_per_epoch,
        image_size=args.image_size,
        lr=args.lr,
        seed=args.seed,
        resume_jit=args.resume_jit,
    )
    print(f"Training complete. Best score = {best:.4f}")


if __name__ == "__main__":
    main()
