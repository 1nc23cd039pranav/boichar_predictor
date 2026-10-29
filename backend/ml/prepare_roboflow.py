"""Merge compatible Roboflow YOLO exports into one normalized detector dataset."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import yaml


TARGET_CLASSES = ("crop", "weed", "straw_residue", "other")


def _read_names(dataset_dir: Path) -> list[str]:
    with (dataset_dir / "data.yaml").open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    names = data["names"]
    return [names[index] for index in range(len(names))] if isinstance(names, dict) else list(names)


def _map_class(name: str) -> int | None:
    value = name.strip().lower().replace("_", " ")
    if value in {"crop", "green"} or value in {"apple", "banana", "cotton", "maize", "corn cobs",
                                                 "soy beans", "sugarcane", "sweetpotato", "wheat",
                                                 "paddy", "rice", "potato", "vegetable"}:
        return 0
    if value == "weed":
        return 1
    if any(token in value for token in ("straw", "residue", "stubble", "trash", "husk", "stover")):
        return 2
    if value in {"soil", "rock", "rocks"}:
        return 3
    return 3


def _convert_label(line: str, source_names: list[str]) -> str | None:
    fields = line.split()
    if len(fields) < 5:
        return None
    source_id = int(float(fields[0]))
    if source_id >= len(source_names):
        return None
    coordinates = [float(item) for item in fields[1:]]
    if len(coordinates) == 4:
        cx, cy, width, height = coordinates
    elif len(coordinates) >= 6 and len(coordinates) % 2 == 0:
        xs = coordinates[0::2]
        ys = coordinates[1::2]
        cx = (min(xs) + max(xs)) / 2
        cy = (min(ys) + max(ys)) / 2
        width = max(xs) - min(xs)
        height = max(ys) - min(ys)
    else:
        return None
    values = (cx, cy, width, height)
    if any(value < 0 or value > 1 for value in values) or width <= 0 or height <= 0:
        return None
    return f"{_map_class(source_names[source_id])} {cx:.6f} {cy:.6f} {width:.6f} {height:.6f}"


def prepare(sources: list[Path], output: Path) -> dict:
    if output.exists():
        shutil.rmtree(output)
    for split in ("train", "val", "test"):
        (output / split / "images").mkdir(parents=True)
        (output / split / "labels").mkdir(parents=True)

    counts = {split: 0 for split in ("train", "val", "test")}
    for source in sources:
        names = _read_names(source)
        source_id = source.name
        for split in ("train", "valid", "test"):
            image_dir = source / split / "images"
            label_dir = source / split / "labels"
            if not image_dir.exists():
                continue
            destination_split = "val" if split == "valid" else split
            for image_index, image in enumerate(sorted(image_dir.iterdir())):
                if image.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
                    continue
                stem = f"{source_id}__{image_index:06d}"
                target_image = output / destination_split / "images" / f"{stem}{image.suffix.lower()}"
                target_label = output / destination_split / "labels" / f"{stem}.txt"
                shutil.copy2(image, target_image)
                source_label = label_dir / f"{image.stem}.txt"
                converted = []
                if source_label.exists():
                    converted = [
                        item for line in source_label.read_text(encoding="utf-8").splitlines()
                        if (item := _convert_label(line, names)) is not None
                    ]
                target_label.write_text("\n".join(converted) + ("\n" if converted else ""), encoding="utf-8")
                counts[destination_split] += 1

    data = {
        "path": str(output.resolve()),
        "train": "train/images",
        "val": "val/images",
        "test": "test/images",
        "names": list(TARGET_CLASSES),
        "nc": len(TARGET_CLASSES),
    }
    with (output / "data.yaml").open("w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, sort_keys=False)
    manifest = {"sources": [str(source) for source in sources], "classes": list(TARGET_CLASSES), "images": counts}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/roboflow_unified"))
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.output), indent=2))


if __name__ == "__main__":
    main()
