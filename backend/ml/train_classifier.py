"""
train_classifier.py - Phase 2: Multi-Scale Agricultural Residue Image Classification.

Dataset provenance:
  - Uses local CC BY 4.0 labeled dataset under backend/data/roboflow/agriculture_waste/.
  - Maps fine-grained agronomic annotations deterministically to 6 platform categories:
      rice_straw       <- "Paddy Straw"
      wheat_straw      <- "Wheat Straw"
      maize_stover     <- "Corn Cobs"
      sugarcane_trash  <- "SugarCane"
      rice_husk        <- "Rice Husk"
      other_residue    <- true non-primary crop/stalk residues (Cotton, Soy beans, Peas, Beans, Sweetpotato)
    (Culinary produce such as fruits/vegetables are excluded rather than polluting other_residue.)
  - Enforces Roboflow base-stem grouping (`name.split('.rf.')[0]`) AND SHA-1 deduplication across
    train/val/test BEFORE view extraction so crops/augmentations of the same photo never leak across splits.
  - Trains EfficientNet-B0 at 224x224 on full-scene + union-ROI + expanded bbox crops so wide field
    photos and closeup residue patches generalize reliably without rice_husk scale bias.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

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

AGRONOMIC_OTHER_LABELS = {
    "cotton",
    "soy beans",
    "peas",
    "beans",
    "sweetpotato",
}


def _map_source_label(raw_name: str) -> str | None:
    clean = raw_name.strip().lower()
    if clean in SOURCE_CLASS_MAP:
        return SOURCE_CLASS_MAP[clean]
    if clean in AGRONOMIC_OTHER_LABELS:
        return "other_residue"
    return None


def _collect_grouped_images(source_dir: Path, max_other_groups: int = 210, seed: int = 42) -> list[dict]:
    """Collect unique source images with SHA-1 dedup and Roboflow base-stem group keys."""
    yaml_path = source_dir / "data.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"Missing data.yaml at {yaml_path}")
    raw_names: list[str] = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))["names"]

    rng = random.Random(seed)
    seen_hashes: set[str] = set()
    by_class_imgs: dict[str, list[dict]] = defaultdict(list)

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

            base_stem = img_path.name.split(".rf.")[0] if ".rf." in img_path.name else img_path.stem
            lines = [ln.strip() for ln in lbl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

            mapped_boxes: list[tuple[str, str, tuple[float, float, float, float]]] = []
            cls_counts: Counter[str] = Counter()
            raw_other_counts: Counter[str] = Counter()
            for line in lines:
                parts = line.split()
                if len(parts) < 5:
                    continue
                cls_id = int(float(parts[0]))
                if cls_id >= len(raw_names):
                    continue
                raw_lbl = raw_names[cls_id].strip().lower()
                mapped = _map_source_label(raw_lbl)
                if mapped is None:
                    continue
                cx, cy, bw, bh = map(float, parts[1:5])
                if bw < 0.03 or bh < 0.03:
                    continue
                mapped_boxes.append((mapped, raw_lbl, (cx, cy, bw, bh)))
                cls_counts[mapped] += 1
                if mapped == "other_residue":
                    raw_other_counts[raw_lbl] += 1

            if not mapped_boxes:
                continue

            dom_label, dom_count = cls_counts.most_common(1)[0]
            # Require >=80% class purity for clean full-scene labeling
            if dom_count / len(mapped_boxes) < 0.80:
                continue

            sub_tag = raw_other_counts.most_common(1)[0][0] if dom_label == "other_residue" else dom_label
            dom_boxes = [box for lbl, _, box in mapped_boxes if lbl == dom_label]
            by_class_imgs[dom_label].append({
                "image_path": str(img_path),
                "group_id": base_stem,
                "label": dom_label,
                "sub_tag": sub_tag,
                "boxes": dom_boxes,
            })

    # Balance other_residue subgroups so Cotton doesn't dominate Peas/Soy/Sweetpotato
    selected: list[dict] = []
    for cls in TARGET_CLASSES:
        items = by_class_imgs[cls]
        if cls == "other_residue" and len(items) > max_other_groups:
            by_sub: dict[str, list[dict]] = defaultdict(list)
            for it in items:
                by_sub[it["sub_tag"]].append(it)
            balanced: list[dict] = []
            sub_keys = sorted(by_sub.keys())
            per_sub = max(1, max_other_groups // max(1, len(sub_keys)))
            for sk in sub_keys:
                rng.shuffle(by_sub[sk])
                balanced.extend(by_sub[sk][:per_sub])
            rng.shuffle(balanced)
            selected.extend(balanced[:max_other_groups])
        else:
            selected.extend(items)
    return selected


def _grouped_stratified_split(
    image_records: list[dict], seed: int = 42
) -> tuple[list[dict], list[dict], list[dict]]:
    """Split source image groups into ~70% train / 15% val / 15% test with zero group leakage."""
    rng = random.Random(seed)
    by_group: dict[str, list[dict]] = defaultdict(list)
    for rec in image_records:
        by_group[rec["group_id"]].append(rec)

    rare_order = ["sugarcane_trash", "rice_husk", "rice_straw", "wheat_straw", "maize_stover", "other_residue"]
    group_split: dict[str, str] = {}

    for cls in rare_order:
        cls_groups = sorted({r["group_id"] for r in image_records if r["label"] == cls and r["group_id"] not in group_split})
        rng.shuffle(cls_groups)
        n = len(cls_groups)
        if n == 0:
            continue
        n_test = max(2, round(n * 0.16)) if n >= 6 else (1 if n >= 3 else 0)
        n_val = max(2, round(n * 0.14)) if n >= 8 else (1 if n >= 4 else 0)
        for idx, gid in enumerate(cls_groups):
            split_name = "test" if idx < n_test else "val" if idx < (n_test + n_val) else "train"
            group_split[gid] = split_name

    train = [r for r in image_records if group_split[r["group_id"]] == "train"]
    val = [r for r in image_records if group_split[r["group_id"]] == "val"]
    test = [r for r in image_records if group_split[r["group_id"]] == "test"]
    return train, val, test


def _union_bbox(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    xs1 = [max(0.0, cx - bw * 0.55) for cx, cy, bw, bh in boxes]
    ys1 = [max(0.0, cy - bh * 0.55) for cx, cy, bw, bh in boxes]
    xs2 = [min(1.0, cx + bw * 0.55) for cx, cy, bw, bh in boxes]
    ys2 = [min(1.0, cy + bh * 0.55) for cx, cy, bw, bh in boxes]
    x1, y1, x2, y2 = min(xs1), min(ys1), max(xs2), max(ys2)
    return ((x1 + x2) * 0.5, (y1 + y2) * 0.5, max(0.05, x2 - x1), max(0.05, y2 - y1))


def _expand_images_to_views(
    image_records: list[dict],
    *,
    is_train: bool,
    target_train_per_class: int = 380,
    seed: int = 42,
) -> list[dict]:
    """Build multi-scale views (full scene + union ROI + context-padded patches) per split."""
    rng = random.Random(seed)
    by_class_views: dict[str, list[dict]] = defaultdict(list)

    for rec in image_records:
        lbl = rec["label"]
        img_p = rec["image_path"]
        gid = rec["group_id"]
        boxes = list(rec["boxes"])

        # 1) Full-frame view (critical for real field uploads)
        by_class_views[lbl].append({
            "image_path": img_p,
            "group_id": gid,
            "bbox": (0.5, 0.5, 1.0, 1.0),
            "label": lbl,
            "is_full": True,
        })

        # 2) Union-of-residue ROI view (simulates segmentation-mask focus crop!)
        ux, uy, uw, uh = _union_bbox(boxes)
        if uw * uh < 0.82:
            by_class_views[lbl].append({
                "image_path": img_p,
                "group_id": gid,
                "bbox": (ux, uy, uw, uh),
                "label": lbl,
                "is_full": False,
            })

        # 3) Diverse individual/context-padded bbox views
        rng.shuffle(boxes)
        max_boxes = 5 if is_train else 2
        added = 0
        for cx, cy, bw, bh in boxes:
            # Expand tight boxes so local straw morphology + neighboring stalks stay visible
            ew = min(1.0, max(bw * 1.45, 0.32))
            eh = min(1.0, max(bh * 1.45, 0.32))
            if ew * eh >= 0.90 and len(boxes) == 1:
                continue
            by_class_views[lbl].append({
                "image_path": img_p,
                "group_id": gid,
                "bbox": (cx, cy, ew, eh),
                "label": lbl,
                "is_full": False,
            })
            added += 1
            if added >= max_boxes:
                break

        # 4) Extra multi-crop context tile during training for sparse single-box classes (rice_husk, sugarcane)
        if is_train and lbl in ("rice_husk", "sugarcane_trash"):
            for tile_box in ((0.5, 0.5, 0.72, 0.72), (0.45, 0.55, 0.75, 0.75)):
                by_class_views[lbl].append({
                    "image_path": img_p,
                    "group_id": gid,
                    "bbox": tile_box,
                    "label": lbl,
                    "is_full": False,
                })

    if not is_train:
        all_views: list[dict] = []
        for cls in TARGET_CLASSES:
            all_views.extend(by_class_views[cls])
        return all_views

    balanced_train: list[dict] = []
    for cls in TARGET_CLASSES:
        items = by_class_views[cls]
        if not items:
            continue
        rng.shuffle(items)
        if len(items) > target_train_per_class:
            # Ensure all full-scene views stay included
            fulls = [x for x in items if x["is_full"]]
            patches = [x for x in items if not x["is_full"]]
            keep_full = fulls[:target_train_per_class]
            rem = max(0, target_train_per_class - len(keep_full))
            balanced_train.extend(keep_full + patches[:rem])
        elif len(items) < int(target_train_per_class * 0.75):
            # Mildly oversample sparse classes while keeping strong image augmentation
            out = list(items)
            while len(out) < int(target_train_per_class * 0.80):
                out.append(rng.choice(items))
            balanced_train.extend(out)
        else:
            balanced_train.extend(items)
    rng.shuffle(balanced_train)
    return balanced_train


class ResiduePatchDataset(Dataset):
    def __init__(self, records: list[dict], transform, input_size: int = 224, image_cache: dict[str, np.ndarray] | None = None):
        self.records = records
        self.transform = transform
        self.input_size = input_size
        self.image_cache = image_cache if image_cache is not None else {}
        for rec in self.records:
            p = rec["image_path"]
            if p not in self.image_cache:
                bgr = cv2.imread(p, cv2.IMREAD_COLOR)
                if bgr is not None:
                    h, w = bgr.shape[:2]
                    longest = max(h, w)
                    if longest > 640:
                        sc = 640.0 / longest
                        bgr = cv2.resize(bgr, (max(1, int(w * sc)), max(1, int(h * sc))), interpolation=cv2.INTER_AREA)
                    self.image_cache[p] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int):
        rec = self.records[idx]
        rgb_full = self.image_cache.get(rec["image_path"])
        if rgb_full is None:
            rgb = np.zeros((self.input_size, self.input_size, 3), dtype=np.uint8)
        elif rec.get("is_full"):
            rgb = rgb_full
        else:
            h, w = rgb_full.shape[:2]
            cx, cy, bw, bh = rec["bbox"]
            x1 = max(0, int((cx - bw * 0.5) * w))
            y1 = max(0, int((cy - bh * 0.5) * h))
            x2 = min(w, int((cx + bw * 0.5) * w))
            y2 = min(h, int((cy + bh * 0.5) * h))
            rgb = rgb_full[y1:y2, x1:x2] if (x2 - x1 > 16 and y2 - y1 > 16) else rgb_full
        pil_img = Image.fromarray(rgb)
        return self.transform(pil_img), CLASS_TO_IDX[rec["label"]], int(bool(rec.get("is_full")))


def train_and_evaluate(
    source_dir: Path,
    epochs: int = 6,
    batch_size: int = 32,
    lr: float = 8e-4,
    max_per_class: int = 380,
    seed: int = 42,
    input_size: int = 224,
) -> dict:
    cv2.setNumThreads(0)
    torch.set_num_threads(8)
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)

    img_records = _collect_grouped_images(source_dir, max_other_groups=210, seed=seed)
    train_imgs, val_imgs, test_imgs = _grouped_stratified_split(img_records, seed=seed)

    train_rec = _expand_images_to_views(
        train_imgs, is_train=True, target_train_per_class=max_per_class, seed=seed
    )
    val_rec = _expand_images_to_views(val_imgs, is_train=False, seed=seed)
    test_rec = _expand_images_to_views(test_imgs, is_train=False, seed=seed)

    print(
        f"[Classifier] Source groups -> train={len(train_imgs)}, val={len(val_imgs)}, test={len(test_imgs)} | "
        f"Views -> train={len(train_rec)}, val={len(val_rec)}, test={len(test_rec)}",
        flush=True,
    )

    train_tf = T.Compose([
        T.RandomResizedCrop((input_size, input_size), scale=(0.55, 1.0), ratio=(0.8, 1.25)),
        T.RandomHorizontalFlip(p=0.5),
        T.RandomVerticalFlip(p=0.2),
        T.RandomRotation(15),
        T.ColorJitter(brightness=0.22, contrast=0.22, saturation=0.20, hue=0.03),
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    eval_tf = T.Compose([
        T.Resize((input_size, input_size)),
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    shared_cache: dict[str, np.ndarray] = {}
    train_loader = DataLoader(ResiduePatchDataset(train_rec, train_tf, input_size, shared_cache), batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(ResiduePatchDataset(val_rec, eval_tf, input_size, shared_cache), batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(ResiduePatchDataset(test_rec, eval_tf, input_size, shared_cache), batch_size=batch_size, shuffle=False, num_workers=0)

    weights = models.EfficientNet_B0_Weights.IMAGENET1K_V1
    model = models.efficientnet_b0(weights=weights)

    # Freeze early/mid stem (0..4), fine-tune deeper feature blocks (5..8) + head for fast CPU convergence
    for idx_blk, block in enumerate(model.features):
        req_grad = idx_blk >= 5
        for param in block.parameters():
            param.requires_grad = req_grad

    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=0.30),
        nn.Linear(in_features, len(TARGET_CLASSES)),
    )

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = model.to(device)

    train_counts = [sum(1 for r in train_rec if r["label"] == c) for c in TARGET_CLASSES]
    max_cnt = max(1, max(train_counts))
    # Smooth power-0.35 weighting avoids extreme bias toward minority classes like rice_husk
    weights_tensor = torch.tensor(
        [min(1.8, max(0.75, (max_cnt / max(1, cnt)) ** 0.35)) for cnt in train_counts],
        dtype=torch.float32,
        device=device,
    )
    criterion = nn.CrossEntropyLoss(weight=weights_tensor, label_smoothing=0.05)

    optimizer = torch.optim.AdamW(
        [
            {"params": list(model.features[5:7].parameters()), "lr": lr * 0.35},
            {"params": list(model.features[7:].parameters()), "lr": lr * 0.70},
            {"params": list(model.classifier.parameters()), "lr": lr},
        ],
        weight_decay=2e-4,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs), eta_min=2e-5)

    best_score = -1.0
    best_state = None
    for epoch in range(1, epochs + 1):
        t0 = time.perf_counter()
        model.train()
        total_loss = 0.0
        for x, y, _ in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            loss = criterion(model(x), y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            optimizer.step()
            total_loss += float(loss.item()) * x.size(0)
        scheduler.step()

        model.eval()
        val_preds, val_targets, val_is_full = [], [], []
        with torch.no_grad():
            for x, y, is_full in val_loader:
                x = x.to(device)
                # Horizontal flip TTA on validation too
                logits = 0.5 * (model(x) + model(torch.flip(x, dims=[3])))
                val_preds.extend(logits.argmax(dim=1).cpu().tolist())
                val_targets.extend(y.tolist())
                val_is_full.extend(is_full.tolist())

        val_f1 = float(f1_score(val_targets, val_preds, average="macro", zero_division=0))
        val_acc = float(accuracy_score(val_targets, val_preds))
        full_idx = [i for i, f in enumerate(val_is_full) if f == 1]
        full_preds = [val_preds[i] for i in full_idx]
        full_tgts = [val_targets[i] for i in full_idx]
        val_full_f1 = float(f1_score(full_tgts, full_preds, average="macro", zero_division=0)) if full_tgts else val_f1
        val_full_acc = float(accuracy_score(full_tgts, full_preds)) if full_tgts else val_acc
        comb = 0.60 * val_full_f1 + 0.40 * val_f1
        dt = time.perf_counter() - t0
        print(
            f"Epoch {epoch:2d}/{epochs} | loss={total_loss/max(1,len(train_rec)):.4f} | "
            f"val_all_acc={val_acc:.4f} val_all_f1={val_f1:.4f} | "
            f"val_full_acc={val_full_acc:.4f} val_full_f1={val_full_f1:.4f} ({dt:.1f}s)",
            flush=True,
        )
        if comb > best_score:
            best_score = comb
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()

    test_preds, test_targets, test_probs, test_is_full = [], [], [], []
    with torch.no_grad():
        for x, y, is_full in test_loader:
            x = x.to(device)
            p1 = torch.softmax(model(x), dim=1)
            p2 = torch.softmax(model(torch.flip(x, dims=[3])), dim=1)
            probs = 0.5 * (p1 + p2)
            test_preds.extend(probs.argmax(dim=1).cpu().tolist())
            test_probs.extend(probs.max(dim=1).values.cpu().tolist())
            test_targets.extend(y.tolist())
            test_is_full.extend(is_full.tolist())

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

    full_idx = [i for i, f in enumerate(test_is_full) if f == 1]
    full_preds = [test_preds[i] for i in full_idx]
    full_targets = [test_targets[i] for i in full_idx]
    full_acc = float(accuracy_score(full_targets, full_preds)) if full_targets else 0.0
    full_f1 = float(f1_score(full_targets, full_preds, average="macro", zero_division=0)) if full_targets else 0.0
    full_report = classification_report(
        full_targets,
        full_preds,
        labels=list(range(len(TARGET_CLASSES))),
        target_names=TARGET_CLASSES,
        output_dict=True,
        zero_division=0,
    ) if full_targets else {}

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    version = f"efficientnet-b0-multiscale-{datetime.now(timezone.utc):%Y%m%d}"
    torch.save(
        {
            "state_dict": model.cpu().state_dict(),
            "classes": TARGET_CLASSES,
            "input_size": input_size,
            "confidence_threshold": 0.42,
            "arch": "efficientnet_b0",
            "version": version,
        },
        str(CHECKPOINT_PATH),
    )

    eval_payload = {
        "model": "EfficientNet-B0 (224x224 Multi-Scale + Flip TTA)",
        "version": version,
        "dataset": "Roboflow Agriculture Waste Valorization (CC BY 4.0) — pure agronomic residue full scenes + context ROIs",
        "classes": TARGET_CLASSES,
        "source_groups": {"train": len(train_imgs), "val": len(val_imgs), "test": len(test_imgs)},
        "splits": {"train": len(train_rec), "val": len(val_rec), "test": len(test_rec)},
        "confidence_threshold": 0.42,
        "test_metrics": {
            "accuracy": round(acc, 4),
            "macro_precision": round(prec, 4),
            "macro_recall": round(rec_score, 4),
            "macro_f1": round(macro_f1, 4),
            "mean_top_confidence": round(float(np.mean(test_probs)) if test_probs else 0.0, 4),
        },
        "full_scene_test_metrics": {
            "n_images": len(full_targets),
            "accuracy": round(full_acc, 4),
            "macro_f1": round(full_f1, 4),
            "per_class": full_report,
        },
        "per_class": report,
        "confusion_matrix": cm,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    EVAL_PATH.write_text(json.dumps(eval_payload, indent=2), encoding="utf-8")
    print(f"[Classifier] Saved {CHECKPOINT_PATH} and {EVAL_PATH}", flush=True)
    print(
        f"[Classifier] All-View Test Acc={acc:.4f}, Macro-F1={macro_f1:.4f} | "
        f"Full-Scene Test (n={len(full_targets)}) Acc={full_acc:.4f}, Macro-F1={full_f1:.4f}",
        flush=True,
    )
    return eval_payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "roboflow" / "agriculture_waste")
    parser.add_argument("--epochs", type=int, default=9)
    parser.add_argument("--max-per-class", type=int, default=400)
    parser.add_argument("--input-size", type=int, default=224)
    args = parser.parse_args()
    train_and_evaluate(
        args.source,
        epochs=args.epochs,
        max_per_class=args.max_per_class,
        input_size=args.input_size,
    )
