"""
prepare_detector_clean.py - Build a balanced, leak-free 4-class YOLO detection dataset
('crop', 'weed', 'straw_residue', 'other') combining:
  - crop_residue (CC BY 4.0)
  - straw_rtpbz (CC BY 4.0)
  - weeds_crops (CC BY 4.0)
  - agriculture_waste straw/husk/cob classes (CC BY 4.0)
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "detector_clean"
CLASSES = ["crop", "weed", "straw_residue", "other"]


def _read_names(ds_dir: Path) -> list[str]:
    cfg = yaml.safe_load((ds_dir / "data.yaml").read_text(encoding="utf-8"))
    names = cfg["names"]
    return [names[i] for i in range(len(names))] if isinstance(names, dict) else list(names)


def _map_class(ds_name: str, raw_cls: str) -> int:
    v = raw_cls.strip().lower().replace("_", " ").replace("-", " ")
    if ds_name == "straw_rtpbz" or any(k in v for k in ("straw", "residue", "stubble", "husk", "cob", "sugarcane", "trash")):
        return 2  # straw_residue
    if "weed" in v:
        return 1  # weed
    if v in {"rock", "soil"}:
        return 3  # other
    return 0  # crop / green


def _line_to_bbox(line: str, ds_name: str, names: list[str]) -> str | None:
    parts = line.strip().split()
    if len(parts) < 5:
        return None
    cid = int(float(parts[0]))
    if cid >= len(names):
        return None
    target_cls = _map_class(ds_name, names[cid])
    vals = [float(x) for x in parts[1:]]
    if len(vals) == 4:
        cx, cy, w, h = vals
    elif len(vals) >= 6 and len(vals) % 2 == 0:
        xs, ys = vals[0::2], vals[1::2]
        x1, x2 = max(0.0, min(xs)), min(1.0, max(xs))
        y1, y2 = max(0.0, min(ys)), min(1.0, max(ys))
        cx, cy, w, h = (x1 + x2) / 2.0, (y1 + y2) / 2.0, x2 - x1, y2 - y1
    else:
        return None
    if w <= 0.005 or h <= 0.005 or not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0):
        return None
    return f"{target_cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"


def build_detector_dataset(seed: int = 42) -> dict:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    for sp in ("train", "val", "test"):
        (OUT_DIR / sp / "images").mkdir(parents=True, exist_ok=True)
        (OUT_DIR / sp / "labels").mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    seen: set[str] = set()
    counts = {"train": 0, "val": 0, "test": 0}

    specs = [
        ("crop_residue", {"train": 100, "valid": 20, "test": 20}),
        ("straw_rtpbz", {"train": 360, "valid": 80, "test": 120}),
        ("weeds_crops", {"train": 360, "valid": 80, "test": 120}),
        ("agriculture_waste", {"train": 360, "valid": 80, "test": 120}),
    ]

    for ds_name, limits in specs:
        src = ROOT / "data" / "roboflow" / ds_name
        if not (src / "data.yaml").exists():
            continue
        names = _read_names(src)
        for sp_src, sp_dst in (("train", "train"), ("valid", "val"), ("test", "test")):
            img_dir = src / sp_src / "images"
            lbl_dir = src / sp_src / "labels"
            if not img_dir.exists():
                continue
            imgs = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            if ds_name == "agriculture_waste":
                # Keep agriculture_waste examples focused on cereal residues where labeled
                straw_imgs = []
                for p in imgs:
                    lp = lbl_dir / f"{p.stem}.txt"
                    if not lp.exists():
                        continue
                    lines = lp.read_text(encoding="utf-8").splitlines()
                    if any(_map_class(ds_name, names[int(float(l.split()[0]))]) == 2 for l in lines if l.split()):
                        straw_imgs.append(p)
                imgs = straw_imgs if straw_imgs else imgs
            if len(imgs) > limits[sp_src]:
                rng.shuffle(imgs)
                imgs = imgs[: limits[sp_src]]

            for img_p in imgs:
                digest = hashlib.sha1(img_p.read_bytes()).hexdigest()
                if digest in seen:
                    continue
                lbl_p = lbl_dir / f"{img_p.stem}.txt"
                if not lbl_p.exists():
                    continue
                boxes = [
                    res
                    for line in lbl_p.read_text(encoding="utf-8").splitlines()
                    if (res := _line_to_bbox(line, ds_name, names)) is not None
                ]
                if not boxes:
                    continue
                seen.add(digest)
                stem = f"{ds_name}_{digest[:12]}"
                shutil.copy2(img_p, OUT_DIR / sp_dst / "images" / f"{stem}{img_p.suffix.lower()}")
                (OUT_DIR / sp_dst / "labels" / f"{stem}.txt").write_text("\n".join(boxes) + "\n", encoding="utf-8")
                counts[sp_dst] += 1

    data_yaml = {
        "path": str(OUT_DIR.resolve()),
        "train": "train/images",
        "val": "val/images",
        "test": "test/images",
        "nc": len(CLASSES),
        "names": CLASSES,
    }
    (OUT_DIR / "data.yaml").write_text(yaml.safe_dump(data_yaml, sort_keys=False), encoding="utf-8")
    return {"splits": counts, "classes": CLASSES, "data_yaml": str(OUT_DIR / "data.yaml")}


if __name__ == "__main__":
    print(json.dumps(build_detector_dataset(), indent=2))
