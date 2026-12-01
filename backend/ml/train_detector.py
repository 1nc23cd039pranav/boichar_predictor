"""Train and evaluate the unified Roboflow detector.

The previous detector run used only 10% of the data and stopped after one
epoch. This entry point defaults to the complete prepared dataset and keeps
evaluation on the untouched test split.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/roboflow_unified/data.yaml"))
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--project", type=Path, default=Path("../checkpoints"))
    parser.add_argument("--name", default="roboflow_detector_full")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--workers", type=int, default=0)
    parser.add_argument("--fraction", type=float, default=1.0)
    parser.add_argument("--patience", type=int, default=10)
    args = parser.parse_args()

    if not 0 < args.fraction <= 1:
        raise ValueError("--fraction must be in the range (0, 1].")
    if args.epochs < 1:
        raise ValueError("--epochs must be positive.")

    data_path = args.data.resolve()
    project_path = args.project.resolve()
    model = YOLO(args.model)
    model.train(
        data=str(data_path),
        epochs=args.epochs,
        batch=args.batch,
        imgsz=args.imgsz,
        device=args.device,
        workers=args.workers,
        fraction=args.fraction,
        patience=args.patience,
        project=str(project_path),
        name=args.name,
        exist_ok=True,
        pretrained=True,
        seed=0,
        deterministic=True,
        val=True,
        plots=True,
    )

    validation = model.val(
        data=str(data_path),
        split="test",
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        plots=True,
        project=str(project_path),
        name=f"{args.name}_test",
        exist_ok=True,
    )
    box = validation.box
    print(
        "test metrics: "
        f"precision={box.mp:.4f} recall={box.mr:.4f} "
        f"mAP50={box.map50:.4f} mAP50-95={box.map:.4f}"
    )


if __name__ == "__main__":
    main()
