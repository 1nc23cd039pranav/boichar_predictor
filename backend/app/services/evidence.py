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
    """Return machine-readable evidence status without claiming performance."""
    residue_masks = _has_files(
        DATA_DIR / "residue",
        ("*.png", "*.tif", "*.tiff", "*.npy"),
    )
    spectral_cubes = _has_files(
        DATA_DIR / "agro_hsr",
        ("*.npy", "*.npz", "*.hdr", "*.h5"),
    )
    lab_yield = _has_files(
        DATA_DIR / "lab",
        ("*.csv", "*.json", "*.parquet"),
    )
    return {
        "checkpoints": {
            "segmentation": (CHECKPOINT_DIR / "seg_resnet50.pt").exists(),
            "spectral": (CHECKPOINT_DIR / "spectral_gan.pt").exists(),
            "regression": (CHECKPOINT_DIR / "mc_lcr_head.pt").exists(),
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
            "segmentation": "validated" if residue_masks else "blocked: real residue masks required",
            "spectral": "validated" if spectral_cubes else "blocked: paired hyperspectral targets required",
            "yield": "validated" if lab_yield else "blocked: independent laboratory yields required",
        },
        "limitations": [
            "CropAndWeed plant/weed labels are not residue ground truth.",
            "The segmentation checkpoint is pretrained on standing vegetation and is a residue proxy.",
            "Agro-HSR sweet-potato spectra do not validate wheat or rice residue.",
            "970 nm is interpolated from 960 and 980 nm; it is not a measured band.",
            "Offset constants and default stubble heights are illustrative assumptions.",
            "Recommendations are decision support, not agronomic prescriptions.",
        ],
    }
