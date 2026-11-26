"""
train_classifier.py - Phase 2: Agricultural Residue Image Classification.

Dataset provenance:
  - Uses local CC BY 4.0 labeled dataset under backend/data/roboflow/agriculture_waste/
    (and optionally straw_rtpbz/ for extra straw examples if needed).
  - Maps fine-grained annotations deterministically to 6 platform categories:
      rice_straw       <- "Paddy Straw"
      wheat_straw      <- "Wheat Straw"
      maize_stover     <- "Corn Cobs"
      sugarcane_trash  <- "SugarCane"
      rice_husk        <- "Rice Husk"
      other_residue    <- other crop/plant waste labels
  - Enforces source-image grouping + SHA-1 deduplication across train/val/test
    so crops from the same source photograph never leak across splits.
  - Trains an EfficientNet-B0 transfer-learning classifier (torchvision) with
    label-smoothed cross-entropy and evaluates Accuracy, Precision, Recall,
    Macro-F1, and Confusion Matrix strictly on the held-out test split.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn
import yaml
from PIL import Image
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms as T

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT_DIR = ROOT.parent / "checkpoints"
CHECKPOINT_PATH = CHECKPOINT_DIR / "residue_classifier.pt"
EVAL_PATH = CHECKPOINT_DIR / "classifier_eval.json"

TARGET_CLASSES = [
    "rice_straw",
    "wheat_straw",
    "maize_stover",
    "sugarcane_trash",
    "rice_husk",
    "other_residue",
]
CLASS_TO_IDX = {c: i for i, c in enumerate(TARGET_CLASSES)}

SOURCE_CLASS_MAP = {
    "paddy straw": "rice_straw",
    "wheat straw": "wheat_straw",
    "corn cobs": "maize_stover",
    "sugarcane": "sugarcane_trash",
    "rice husk": "rice_husk",
}


def _map_source_label(raw_name: str) -> str:
    clean = raw_name.strip().lower()
    if clean in SOURCE_CLASS_MAP:
        return SOURCE_CLASS_MAP[clean]
    if clean in {"soy beans", "cotton", "peas", "beans", "potato", "sweetpotato", "apple", "banana"}:
        return "other_residue"
    return "other_residue"


def _collect_patch_records(source_dir: Path, max_per_class: int = 360, seed: int = 42) -> list[dict]:
    yaml_path = source_dir / "data.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"Missing data.yaml at {yaml_path}")
    raw_names: list[str] = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))["names"]

    rng = random.Random(seed)
    seen_hashes: set[str] = set()
    by_class: dict[str, list[dict]] = defaultdict(list)

    for split in ("train", "valid", "test"):
        img_dir = source_dir / split / "images"
        lbl_dir = source_dir / split / "labels"
        if not img_dir.exists():
            continue
        for img_path in sorted(img_dir.iterdir()):
            if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            raw_bytes = img_path.read_bytes()
            digest = hashlib.sha1(raw_bytes).hexdigest()
            if digest in seen_hashes:
                continue
            seen_hashes.add(digest)

            lbl_path = lbl_dir / f"{img_path.stem}.txt"
            if not lbl_path.exists():
                continue

            # Extract unique group id so patches from the same image stay together
            group_id = f"{split}_{img_path.stem.split('.rf.')[0]}"
            lines = [ln.strip() for ln in lbl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for line in lines:
                parts = line.split()
                if len(parts) < 5:
                    continue
                cls_id = int(float(parts[0]))
                if cls_id >= len(raw_names):
                    continue
                mapped = _map_source_label(raw_names[cls_id])
                cx, cy, bw, bh = map(float, parts[1:5])
                if bw < 0.04 or bh < 0.04:
                    continue
                by_class[mapped].append({
                    "image_path": str(img_path),
                    "group_id": group_id,
                    "bbox": (cx, cy, bw, bh),
                    "label": mapped,
                })

    selected: list[dict] = []
    for cls in TARGET_CLASSES:
        items = by_class[cls]
        rng.shuffle(items)
        selected.extend(items[:max_per_class])
    return selected


def _grouped_stratified_split(records: list[dict], seed: int = 42) -> tuple[list[dict], list[dict], list[dict]]:
    """Split by group_id per class into 70% train / 15% val / 15% test with zero group leakage."""
    rng = random.Random(seed)
    # Assign every group_id deterministically to train/val/test while prioritizing rare classes
    by_group: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        by_group[rec["group_id"]].append(rec)

    rare_order = ["rice_husk", "sugarcane_trash", "rice_straw", "maize_stover", "wheat_straw", "other_residue"]
    group_split: dict[str, str] = {}
    counts: dict[str, dict[str, int]] = {s: defaultdict(int) for s in ("train", "val", "test")}

    for cls in rare_order:
        cls_groups = sorted({r["group_id"] for r in records if r["label"] == cls and r["group_id"] not in group_split})
        rng.shuffle(cls_groups)
        n = len(cls_groups)
        if n == 0:
            continue
        n_test = max(1, round(n * 0.15)) if n >= 3 else 0
        n_val = max(1, round(n * 0.15)) if n >= 4 else 0
        for idx, gid in enumerate(cls_groups):
            split_name = "test" if idx < n_test else "val" if idx < (n_test + n_val) else "train"
            group_split[gid] = split_name
            for r in by_group[gid]:
                counts[split_name][r["label"]] += 1

    train = [r for r in records if group_split[r["group_id"]] == "train"]
    val = [r for r in records if group_split[r["group_id"]] == "val"]
    test = [r for r in records if group_split[r["group_id"]] == "test"]
    return train, val, test


class ResiduePatchDataset(Dataset):
    def __init__(self, records: list[dict], transform):
        self.records = records
        self.transform = transform

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int):
        rec = self.records[idx]
        bgr = cv2.imread(rec["image_path"], cv2.IMREAD_COLOR)
        if bgr is None:
            rgb = np.zeros((160, 160, 3), dtype=np.uint8)
        else:
            h, w = bgr.shape[:2]
            cx, cy, bw, bh = rec["bbox"]
            x1 = max(0, int((cx - bw * 0.55) * w))
            y1 = max(0, int((cy - bh * 0.55) * h))
            x2 = min(w, int((cx + bw * 0.55) * w))
            y2 = min(h, int((cy + bh * 0.55) * h))
            crop = bgr[y1:y2, x1:x2] if (x2 - x1 > 8 and y2 - y1 > 8) else bgr
            rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb)
        return self.transform(pil_img), CLASS_TO_IDX[rec["label"]]


def train_and_evaluate(
    source_dir: Path,
    epochs: int = 5,
    batch_size: int = 32,
    lr: float = 8e-4,
    max_per_class: int = 320,
    seed: int = 42,
) -> dict:
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)

    records = _collect_patch_records(source_dir, max_per_class=max_per_class, seed=seed)
    train_rec, val_rec, test_rec = _grouped_stratified_split(records, seed=seed)
    print(f"[Classifier] Samples -> train={len(train_rec)}, val={len(val_rec)}, test={len(test_rec)}")

    train_tf = T.Compose([
        T.Resize((160, 160)),
        T.RandomHorizontalFlip(),
        T.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15),
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    eval_tf = T.Compose([
        T.Resize((160, 160)),
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    train_loader = DataLoader(ResiduePatchDataset(train_rec, train_tf), batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(ResiduePatchDataset(val_rec, eval_tf), batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(ResiduePatchDataset(test_rec, eval_tf), batch_size=batch_size, shuffle=False, num_workers=0)

    weights = models.EfficientNet_B0_Weights.IMAGENET1K_V1
    model = models.efficientnet_b0(weights=weights)
    # Fine-tune last feature blocks + classifier head for fast CPU convergence
    for param in model.features[:-2].parameters():
        param.requires_grad = False
    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=0.25),
        nn.Linear(in_features, len(TARGET_CLASSES)),
    )

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = model.to(device)

    # Inverse frequency weights capped so rare rice_husk learns cleanly
    train_counts = [sum(1 for r in train_rec if r["label"] == c) for c in TARGET_CLASSES]
    weights_tensor = torch.tensor(
        [min(6.0, max(1.0, (len(train_rec) / max(1, cnt)) / len(TARGET_CLASSES))) for cnt in train_counts],
        dtype=torch.float32,
        device=device,
    )
    criterion = nn.CrossEntropyLoss(weight=weights_tensor, label_smoothing=0.05)
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=1e-4)

    best_val_f1 = -1.0
    best_state = None
    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            loss = criterion(model(x), y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * x.size(0)

        model.eval()
        val_preds, val_targets = [], []
        with torch.no_grad():
            for x, y in val_loader:
                logits = model(x.to(device))
                val_preds.extend(logits.argmax(dim=1).cpu().tolist())
                val_targets.extend(y.tolist())
        val_f1 = float(f1_score(val_targets, val_preds, average="macro", zero_division=0))
        val_acc = float(accuracy_score(val_targets, val_preds))
        print(f"Epoch {epoch}/{epochs} | train_loss={total_loss/max(1,len(train_rec)):.4f} val_acc={val_acc:.4f} val_macro_f1={val_f1:.4f}")
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()

    test_preds, test_targets, test_probs = [], [], []
    with torch.no_grad():
        for x, y in test_loader:
            logits = model(x.to(device))
            probs = torch.softmax(logits, dim=1)
            test_preds.extend(probs.argmax(dim=1).cpu().tolist())
            test_probs.extend(probs.max(dim=1).values.cpu().tolist())
            test_targets.extend(y.tolist())

    acc = float(accuracy_score(test_targets, test_preds))
    prec = float(precision_score(test_targets, test_preds, average="macro", zero_division=0))
    rec_score = float(recall_score(test_targets, test_preds, average="macro", zero_division=0))
    macro_f1 = float(f1_score(test_targets, test_preds, average="macro", zero_division=0))
    cm = confusion_matrix(test_targets, test_preds, labels=list(range(len(TARGET_CLASSES)))).tolist()
    report = classification_report(
        test_targets,
        test_preds,
        labels=list(range(len(TARGET_CLASSES))),
        target_names=TARGET_CLASSES,
        output_dict=True,
        zero_division=0,
    )

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    version = f"efficientnet-b0-agriwaste-{datetime.now(timezone.utc):%Y%m%d}"
    torch.save(
        {
            "state_dict": model.cpu().state_dict(),
            "classes": TARGET_CLASSES,
            "input_size": 160,
            "confidence_threshold": 0.45,
            "version": version,
        },
        str(CHECKPOINT_PATH),
    )

    eval_payload = {
        "model": "EfficientNet-B0",
        "version": version,
        "dataset": "Roboflow Agriculture Waste Valorization (CC BY 4.0) — cropped residue patches",
        "classes": TARGET_CLASSES,
        "splits": {"train": len(train_rec), "val": len(val_rec), "test": len(test_rec)},
        "confidence_threshold": 0.45,
        "test_metrics": {
            "accuracy": round(acc, 4),
            "macro_precision": round(prec, 4),
            "macro_recall": round(rec_score, 4),
            "macro_f1": round(macro_f1, 4),
            "mean_top_confidence": round(float(np.mean(test_probs)) if test_probs else 0.0, 4),
        },
        "per_class": report,
        "confusion_matrix": cm,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    EVAL_PATH.write_text(json.dumps(eval_payload, indent=2), encoding="utf-8")
    print(f"[Classifier] Saved {CHECKPOINT_PATH} and {EVAL_PATH}")
    print(f"[Classifier] Test Acc={acc:.4f}, Macro-F1={macro_f1:.4f}, Precision={prec:.4f}, Recall={rec_score:.4f}")
    return eval_payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "roboflow" / "agriculture_waste")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--max-per-class", type=int, default=260)
    args = parser.parse_args()
    train_and_evaluate(args.source, epochs=args.epochs, max_per_class=args.max_per_class)
