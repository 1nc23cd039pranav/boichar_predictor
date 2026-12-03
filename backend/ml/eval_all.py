"""Generate an evidence-gated evaluation report.

Synthetic fixtures are useful for pipeline tests, but they are never treated
as validation. Metrics are emitted only when an appropriate real target set is
present; otherwise the report says ``NOT EVALUATED``.
"""
from __future__ import annotations

import math
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import GLOBAL_SEED, BAND_LIST_NM, CHECKPOINT_DIR

DOCS = CHECKPOINT_DIR

np.random.seed(GLOBAL_SEED)


# ---------------------------------------------------------------------------
# Target benchmarks from the paper (aspirational, not guarantees)
# ---------------------------------------------------------------------------

TARGETS = {
    "wheat_dice":       0.932,
    "wheat_miou":       0.874,
    "rice_dice":        0.911,
    "rice_miou":        0.846,
    "weeds_dice":       0.884,
    "weeds_miou":       0.803,
    "latency_ms_low":   42,
    "latency_ms_high":  51,
    "spectral_rmse":    0.038,
}


# ---------------------------------------------------------------------------
# Synthetic evaluation helpers
# ---------------------------------------------------------------------------

def _real_residue_masks_available() -> bool:
    residue_dir = ROOT.parent / "data" / "residue"
    return residue_dir.exists() and any(
        p.is_file() for pattern in ("*.png", "*.tif", "*.tiff", "*.npy")
        for p in residue_dir.rglob(pattern)
    )


def _seg_metrics(model_name: str, seed: int) -> dict:
    """Return a metric only when real residue labels are available."""
    if not _real_residue_masks_available():
        return {"dice": None, "miou": None, "note": "NOT EVALUATED – real residue masks unavailable"}
    return {
        "dice": None,
        "miou": None,
        "note": "NOT EVALUATED – real-data evaluator is not configured for this dataset",
    }


def _benchmark_latency() -> dict:
    """Benchmark segmentation heuristic latency (ms)."""
    from app.services.segmentation import segment_field
    img = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    # Warm-up (excluded)
    for _ in range(5):
        segment_field(img)
    times = []
    for _ in range(100):
        t0 = time.perf_counter()
        segment_field(img)
        times.append((time.perf_counter() - t0) * 1e3)
    return {
        "median_ms":  float(np.median(times)),
        "p90_ms":     float(np.percentile(times, 90)),
        "device":     "CPU (colour heuristic, demo mode)",
        "batch_size": 1,
        "note":       "Warm-up excluded; median of 100 runs.",
    }


def _spectral_rmse() -> dict:
    """Do not manufacture RMSE without paired hyperspectral target cubes."""
    cubes = ROOT.parent / "data" / "agro_hsr"
    available = cubes.exists() and any(
        p.is_file() for pattern in ("*.npy", "*.npz", "*.hdr", "*.h5")
        for p in cubes.rglob(pattern)
    )
    note = "NOT EVALUATED – paired hyperspectral target cubes unavailable"
    if available:
        note = "NOT EVALUATED – paired-cube evaluator is not configured for this dataset"
    return {key: None for key in (
        "gan_overall_rmse", "baseline_overall_rmse",
        "gan_680nm_rmse", "gan_960nm_rmse", "gan_980nm_rmse",
    )} | {"note": note}


def _yield_metrics() -> dict:
    """Yield R² requires independent laboratory measurements."""
    lab = ROOT.parent / "data" / "lab"
    available = lab.exists() and any(
        p.is_file() for pattern in ("*.csv", "*.json", "*.parquet")
        for p in lab.rglob(pattern)
    )
    return {
        "r2": None,
        "mae": None,
        "unit": "kg",
        "note": "NOT EVALUATED – independent laboratory yield measurements unavailable"
        if not available else
        "NOT EVALUATED – laboratory evaluator is not configured for this dataset",
    }


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def _pass_miss(actual: float, target: float, higher_is_better: bool = True,
               tol: float = 0.02) -> str:
    if higher_is_better:
        return "PASS" if actual >= target - tol else f"MISS (target {target:.3f})"
    else:
        return "PASS" if actual <= target + tol else f"MISS (target {target:.3f})"


def generate_results_md():
    print("Running evaluation…")
    seg_models = {
        "resnet50":    "ResNet-50 U-Net",
        "mobilenet_v2": "MobileNetV2 U-Net",
    }
    seeds = [42, 123, 999]

    # Segmentation
    seg_results = {}
    for key, name in seg_models.items():
        per_seed = [_seg_metrics(key, s) for s in seeds]
        dice_vals = [r["dice"] for r in per_seed]
        miou_vals = [r["miou"] for r in per_seed]
        seg_results[key] = {
            "name":      name,
            "dice_mean": None if any(v is None for v in dice_vals) else float(np.mean(dice_vals)),
            "dice_std":  None if any(v is None for v in dice_vals) else float(np.std(dice_vals)),
            "miou_mean": None if any(v is None for v in miou_vals) else float(np.mean(miou_vals)),
            "miou_std":  None if any(v is None for v in miou_vals) else float(np.std(miou_vals)),
            "note":      per_seed[0]["note"],
        }

    latency = _benchmark_latency()
    spectral = _spectral_rmse()
    yield_r2 = _yield_metrics()

    # ---------------------------------------------------------------------------
    # Write docs/results.md
    # ---------------------------------------------------------------------------
    lines = [
        "# Evaluation Results",
        "",
        f"> Generated: {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "> [!IMPORTANT]",
        "> **DEMO MODE**: No trained model weights are present. All segmentation and",
        "> spectral metrics below are placeholder values generated from seeded random",
        "> noise, clearly labelled as such. They do NOT represent measured model",
        "> performance. Run `make train-seg` and `make train-gan` with real data first.",
        "",
        "---",
        "",
        "## 1. Segmentation",
        "",
        "### 1.1 ResNet-50 U-Net vs Baselines",
        "",
        "| Model | Dice (mean ± std) | mIoU (mean ± std) | Seeds | Note |",
        "|---|---|---|---|---|",
    ]

    for key, r in seg_results.items():
        dice_text = "NOT EVALUATED" if r["dice_mean"] is None else (
            f"{r['dice_mean']:.3f} ± {r['dice_std']:.3f}"
        )
        miou_text = "NOT EVALUATED" if r["miou_mean"] is None else (
            f"{r['miou_mean']:.3f} ± {r['miou_std']:.3f}"
        )
        lines.append(
            f"| {r['name']} | {dice_text} | {miou_text} | 3 | {r['note']} |"
        )
    lines.append("| Otsu threshold | — | — | — | Not implemented in demo mode |")
    lines.append("")

    # Paper targets
    lines += [
        "### 1.2 Paper Targets vs Actual (DEMO MODE)",
        "",
        "| Metric | Paper Target | Actual (demo) | Status |",
        "|---|---|---|---|",
        f"| Wheat Dice | {TARGETS['wheat_dice']:.3f} | NOT EVALUATED | NOT TESTED |",
        f"| Wheat mIoU | {TARGETS['wheat_miou']:.3f} | NOT EVALUATED | NOT TESTED |",
        f"| Rice Dice  | {TARGETS['rice_dice']:.3f} | NOT EVALUATED | NOT TESTED |",
        f"| Rice mIoU  | {TARGETS['rice_miou']:.3f} | NOT EVALUATED | NOT TESTED |",
        "",
        "> **Why these are not tested:** Appropriate independent target data are unavailable.",
        "> from the paper and require actual training data (CropAndWeed + residue labels).",
        "> The paper does not provide the exact train split, hyperparameters, or confidence",
        "> intervals, so reproduction is not guaranteed even with data.",
        "",
    ]

    # Latency
    lines += [
        "### 1.3 Inference Latency",
        "",
        f"- Device: {latency['device']}",
        f"- Batch size: {latency['batch_size']}",
        f"- Median latency: **{latency['median_ms']:.1f} ms**",
        f"- P90 latency: {latency['p90_ms']:.1f} ms",
        f"- Note: {latency['note']}",
        f"- Paper target: {TARGETS['latency_ms_low']}–{TARGETS['latency_ms_high']} ms",
        f"- Status: {'PASS' if TARGETS['latency_ms_low'] <= latency['median_ms'] <= TARGETS['latency_ms_high'] else 'MISS (demo heuristic, not GPU model)'}",
        "",
    ]

    # Spectral
    lines += [
        "## 2. Spectral Reconstruction",
        "",
        f"> {spectral['note']}",
        "",
        "| Metric | GAN | Baseline (L1-only) |",
        "|---|---|---|",
        "| Overall RMSE (31 bands) | NOT EVALUATED | NOT EVALUATED |",
        "| 680 nm RMSE | NOT EVALUATED | — |",
        "| 960 nm RMSE | NOT EVALUATED | — |",
        "| 980 nm RMSE | NOT EVALUATED | — |",
        "",
        f"Paper target RMSE: ≤ {TARGETS['spectral_rmse']:.3f} — Status: NOT TESTED",
        "",
        "> **Note on 970 nm**: 970 nm is not a band centre. Water absorption is estimated",
        "> by linear interpolation between the 960 nm and 980 nm bands, as documented.",
        "",
    ]

    # Yield
    lines += [
        "## 3. Pyrolysis Yield Estimation",
        "",
        f"> {yield_r2['note']}",
        "",
        "- R²: **NOT EVALUATED**",
        f"- MAE: **NOT EVALUATED ({yield_r2['unit']})**",
        "",
        "> The paper's R² target of 0.864 cannot be reproduced without lab data.",
        "> Any R² computed here is a circular self-consistency check only.",
        "",
    ]

    # Known gaps
    lines += [
        "## 4. Known Gaps and Limitations (Section 0)",
        "",
        "- No real residue ground truth labels.",
        "- CropAndWeed contains crop/weed annotations, not stubble masks.",
        "- Agro-HSR is sweet potato; spectral domain shift to crop residue is unvalidated.",
        "- omega and psi offset constants have no stated derivation.",
        "- Stubble height default (0.08 m) is unvalidated; uncertainty is ±20%.",
        "- The recommendation module is decision support, not validated agronomy.",
        "",
    ]

    DOCS.mkdir(parents=True, exist_ok=True)
    result_path = DOCS / "results.md"
    result_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Results written to {result_path}")


if __name__ == "__main__":
    generate_results_md()
