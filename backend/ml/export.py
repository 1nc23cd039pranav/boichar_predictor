"""
export.py - Model export utility (TorchScript and ONNX).

Exports:
  - Segmentation model (ResNet-50 / MobileNetV2 U-Net) to TorchScript (.pt) and ONNX (.onnx).
  - Spectral Generator to TorchScript (.pt) and ONNX (.onnx).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import CHECKPOINT_DIR, NUM_BANDS

try:
    import torch
    import torch.nn as nn
    TORCH_OK = True
except ImportError:
    TORCH_OK = False

try:
    import segmentation_models_pytorch as smp
    SMP_OK = True
except ImportError:
    SMP_OK = False


def export_models(out_dir: Path = CHECKPOINT_DIR):
    if not TORCH_OK:
        print("[ERROR] PyTorch required for model export.")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Exporting model definitions to {out_dir}...")

    # 1. Export segmentation model
    try:
        if SMP_OK:
            seg_model = smp.Unet(
                encoder_name="resnet50",
                encoder_weights=None,
                in_channels=3,
                classes=1,
            )
            seg_model.eval()

            # Dummy input: (1, 3, 480, 640)
            dummy_input = torch.randn(1, 3, 480, 640)

            # TorchScript
            traced_seg = torch.jit.trace(seg_model, dummy_input)
            ts_path = out_dir / "seg_resnet50.pt"
            traced_seg.save(str(ts_path))
            print(f"[OK] Exported TorchScript segmentation model: {ts_path}")

            # ONNX
            try:
                onnx_path = out_dir / "seg_resnet50.onnx"
                torch.onnx.export(
                    seg_model,
                    dummy_input,
                    str(onnx_path),
                    input_names=["input_rgb"],
                    output_names=["output_logits"],
                    opset_version=14,
                )
                print(f"[OK] Exported ONNX segmentation model: {onnx_path}")
            except Exception as e:
                print(f"[NOTE] ONNX segmentation export skipped: {e}")
    except Exception as e:
        print(f"[NOTE] Segmentation export skipped: {e}")

    # 2. Export spectral model
    try:
        from ml.train_gan import SpectralGenerator
        spec_model = SpectralGenerator(num_bands=NUM_BANDS)
        spec_model.eval()
        dummy_rgb = torch.randn(1, 3)

        traced_spec = torch.jit.trace(spec_model, dummy_rgb)
        ts_spec_path = out_dir / "spectral_gan.pt"
        traced_spec.save(str(ts_spec_path))
        print(f"[OK] Exported TorchScript spectral generator: {ts_spec_path}")

        try:
            onnx_spec_path = out_dir / "spectral_gan.onnx"
            torch.onnx.export(
                spec_model,
                dummy_rgb,
                str(onnx_spec_path),
                input_names=["input_rgb"],
                output_names=["output_spectrum"],
                opset_version=14,
            )
            print(f"[OK] Exported ONNX spectral model: {onnx_spec_path}")
        except Exception as e:
            print(f"[NOTE] ONNX spectral export skipped: {e}")
    except Exception as e:
        print(f"[NOTE] Spectral generator export skipped: {e}")


if __name__ == "__main__":
    export_models()
