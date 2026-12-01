"""eval_spectral.py - Evaluate RGB-to-Hyperspectral SpectralGenerator and 970 nm interpolation on Agro-HSR cubes."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from scipy.interpolate import CubicSpline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import BAND_LIST_NM, CHECKPOINT_DIR  # noqa: E402
from mat_hdf5_reader import read_mat_cube_pure  # noqa: E402
from train_gan import SpectralGenerator  # noqa: E402

EVAL_OUT = CHECKPOINT_DIR / "spectral_eval.json"


def evaluate_spectral() -> dict:
    agro_dir = ROOT / "data" / "agro_hsr_sample" / "Agro-HSR"
    rgb_dir = agro_dir / "Test_RGB"
    spec_dir = agro_dir / "Test_Spec"
    ckpt_path = CHECKPOINT_DIR / "spectral_gan.pt"

    if not ckpt_path.exists() or not rgb_dir.exists() or not spec_dir.exists():
        payload = {
            "status": "unavailable",
            "note": "spectral_gan.pt or Agro-HSR Test_RGB/Test_Spec not found locally.",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
        }
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        EVAL_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    gen = SpectralGenerator()
    if isinstance(ckpt, dict) and "generator" in ckpt:
        gen.load_state_dict(ckpt["generator"])
    elif isinstance(ckpt, dict) and "state_dict" in ckpt:
        gen.load_state_dict(ckpt["state_dict"])
    else:
        gen = ckpt
    gen.eval()

    i680 = BAND_LIST_NM.index(680)
    i920 = BAND_LIST_NM.index(920)
    i940 = BAND_LIST_NM.index(940)
    i960 = BAND_LIST_NM.index(960)
    i980 = BAND_LIST_NM.index(980)
    i1000 = BAND_LIST_NM.index(1000)

    rmses, mae_680, mae_960, mae_980 = [], [], [], []
    loo_lin_errs, loo_cs_errs = [], []
    per_sample = []

    for rgb_p in sorted(rgb_dir.glob("Test_*.jpg")):
        mat_p = spec_dir / f"{rgb_p.stem}.mat"
        if not mat_p.exists():
            continue
        rgb = np.asarray(Image.open(rgb_p).convert("RGB"), dtype=np.float32) / 255.0
        cube = read_mat_cube_pure(mat_p, "cube")
        spec = cube.reshape(cube.shape[0], -1).mean(axis=1)
        smin, smax = float(spec.min()), float(spec.max())
        spec_norm = (spec - smin) / (smax - smin) if smax > smin else spec

        with torch.no_grad():
            pred = gen(torch.from_numpy(rgb.mean(axis=(0, 1))).unsqueeze(0))[0].numpy()

        err = pred - spec_norm
        rmse = float(np.sqrt(np.mean(err ** 2)))
        e680 = float(abs(err[i680]))
        e960 = float(abs(err[i960]))
        e980 = float(abs(err[i980]))
        rmses.append(rmse)
        mae_680.append(e680)
        mae_960.append(e960)
        mae_980.append(e980)

        # Leave-one-out interpolation benchmark at 960 nm from [920, 940, 980, 1000]
        y_true = float(spec_norm[i960])
        y_lin = 0.5 * (float(spec_norm[i940]) + float(spec_norm[i980]))
        cs = CubicSpline(
            [920.0, 940.0, 980.0, 1000.0],
            [float(spec_norm[i920]), float(spec_norm[i940]), float(spec_norm[i980]), float(spec_norm[i1000])],
            bc_type="natural",
        )
        y_cs = float(cs(960.0))
        loo_lin_errs.append(abs(y_lin - y_true))
        loo_cs_errs.append(abs(y_cs - y_true))

        per_sample.append({
            "sample": rgb_p.stem,
            "rmse_31bands": round(rmse, 4),
            "abs_err_680nm": round(e680, 4),
            "abs_err_960nm": round(e960, 4),
            "abs_err_980nm": round(e980, 4),
        })

    payload = {
        "status": "evaluated_on_agro_hsr_canopy",
        "model": "spectral_gan (SpectralGenerator RGB->31 bands)",
        "dataset": f"Agro-HSR Test_RGB + Test_Spec (n={len(rmses)} paired 512x512x31 cubes)",
        "domain_note": (
            "Agro-HSR contains live sweet-potato foliage spectra, NOT senescent crop straw. "
            "Metrics measure within-dataset Agro-HSR spectral reconstruction; cross-domain transfer "
            "to dry agricultural straw requires paired straw spectrometer ground truth."
        ),
        "metrics": {
            "overall_rmse_31bands": round(float(np.mean(rmses)), 4) if rmses else None,
            "rmse_std": round(float(np.std(rmses)), 4) if rmses else None,
            "mae_680nm": round(float(np.mean(mae_680)), 4) if mae_680 else None,
            "mae_960nm": round(float(np.mean(mae_960)), 4) if mae_960 else None,
            "mae_980nm": round(float(np.mean(mae_980)), 4) if mae_980 else None,
        },
        "interpolation_970nm_benchmark": {
            "method_used_in_service": "cubic_spline([940, 960, 980, 1000])",
            "proxy_loo_wavelength_nm": 960,
            "linear_mae": round(float(np.mean(loo_lin_errs)), 5) if loo_lin_errs else None,
            "cubic_spline_mae": round(float(np.mean(loo_cs_errs)), 5) if loo_cs_errs else None,
            "note": "Evaluated via leave-one-band-out at 960 nm across Agro-HSR NIR plateau because 970 nm is not directly sampled.",
        },
        "per_sample": per_sample,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    print(json.dumps(evaluate_spectral(), indent=2))
