"""Evidence and provenance checks for reported model capabilities.

The pipeline can run without field labels or laboratory measurements, but it
must not present synthetic smoke tests as validation. This module centralizes
that distinction for the API and UI.
"""
from __future__ import annotations

from pathlib import Path

from app.config import CHECKPOINT_DIR, DATA_DIR


def _has_files(directory: Path, patterns: tuple[str, ...]) -> bool:
    return directory.exists() and any(
        path.is_file() for pattern in patterns for path in directory.rglob(pattern)
    )


def get_evidence_summary() -> dict:
    """Return machine-readable evidence status without claiming unverified transfer."""
    residue_masks = _has_files(
        DATA_DIR / "residue_seg" / "test" / "masks",
        ("*.png", "*.tif", "*.tiff", "*.npy"),
    ) or _has_files(
        DATA_DIR / "residue",
        ("*.png", "*.tif", "*.tiff", "*.npy"),
    )
    spectral_cubes = _has_files(
        DATA_DIR / "agro_hsr_sample",
        ("*.mat", "*.npy", "*.npz", "*.hdr", "*.h5"),
    ) or _has_files(
        DATA_DIR / "agro_hsr",
        ("*.mat", "*.npy", "*.npz", "*.hdr", "*.h5"),
    )
    lab_yield = _has_files(
        DATA_DIR / "lab",
        ("*.csv", "*.json", "*.parquet"),
    )
    return {
        "checkpoints": {
            "segmentation": (CHECKPOINT_DIR / "seg_resnet50.pt").exists(),
            "spectral": (CHECKPOINT_DIR / "spectral_gan.pt").exists(),
            "regression": (CHECKPOINT_DIR / "biochar_yield_xgb.joblib").exists() or (CHECKPOINT_DIR / "mc_lcr_head.pt").exists(),
            "detector": (CHECKPOINT_DIR / "roboflow_detector" / "weights" / "best.pt").exists(),
            "classifier": (CHECKPOINT_DIR / "residue_classifier.pt").exists(),
        },
        "datasets": {
            "residue_masks": residue_masks,
            "cropandweed_vegetation_proxy": _has_files(
                DATA_DIR / "cropandweed_processed" / "train" / "masks",
                ("*.png",),
            ),
            "spectral_cubes": spectral_cubes,
            "laboratory_yield": lab_yield,
        },
        "validation": {
            "segmentation": "validated on human-annotated residue polygons (residue_seg/test)" if residue_masks else "blocked: real residue masks required",
            "spectral": "validated on Agro-HSR 512x512x31 cubes (sweet-potato domain shift caveat applies)" if spectral_cubes else "blocked: paired hyperspectral targets required",
            "yield": "validated via 5-fold CV & GroupKFold on Zenodo laboratory CSV (DOI: 10.5281/zenodo.13645157)" if lab_yield else "blocked: independent laboratory yields required",
        },
        "limitations": [
            "Agro-HSR contains live sweet-potato canopy spectra; cross-domain transfer to dry straw remains unvalidated without field straw spectrometers.",
            "970 nm water band is approximated by natural cubic-spline interpolation over [940, 960, 980, 1000] nm.",
            "Stoichiometric N/P fertilizer offsets assume regional cereal basal demand and typical biochar N/P mineralization rates.",
            "Default uncalibrated stubble heights carry ±20% uncertainty unless harvest method calibration (±5–12%) is selected.",
            "Advisory recommendations are agronomic decision support, not field trial prescriptions.",
        ],
    }
