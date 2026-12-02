"""
config.py - All project-wide constants and environment configuration.
Every tunable constant lives here so callers can override without editing logic.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT_DIR: Path = Path(__file__).resolve().parents[2]
DATA_DIR: Path = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _resolve_checkpoint_dir() -> Path:
    """Resolve the model checkpoint directory across local, Docker (/checkpoints), and Render layouts."""
    candidates: list[Path] = []
    env_dir = os.getenv("CHECKPOINT_DIR", "").strip()
    if env_dir:
        p = Path(env_dir)
        candidates.append(p if p.is_absolute() else (ROOT_DIR / p).resolve())
    candidates.extend([
        ROOT_DIR / "checkpoints",
        Path("/checkpoints"),
        ROOT_DIR / "backend" / "checkpoints",
        Path.cwd() / "checkpoints",
    ])
    for cand in candidates:
        if cand.exists() and any(
            (cand / fn).exists()
            for fn in ("seg_resnet50.pt", "seg_resnet50_fp16.pt", "residue_classifier.pt", "spectral_gan.pt", "biochar_yield_xgb.joblib")
        ):
            return cand
    return candidates[0]

# ---------------------------------------------------------------------------
# Load environment BEFORE reading any path/DB/secret variables
# ---------------------------------------------------------------------------
load_dotenv(ROOT_DIR / ".env")

CHECKPOINT_DIR: Path = _resolve_checkpoint_dir()

_raw_db_path = os.getenv("DATABASE_PATH", "").strip()
if _raw_db_path:
    _p = Path(_raw_db_path)
    DATABASE_PATH: Path = _p if _p.is_absolute() else (ROOT_DIR / _p).resolve()
else:
    DATABASE_PATH = (DATA_DIR / "analysis.sqlite3").resolve()

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
GEMINI_BASE_URL: str = os.getenv("GEMINI_BASE_URL", "").strip()
GOOGLE_GENAI_USE_VERTEXAI: str = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").strip()
VERTEXAI_PROJECT: str = os.getenv("VERTEXAI_PROJECT", "").strip()
VERTEXAI_LOCATION: str = os.getenv("VERTEXAI_LOCATION", "us-central1").strip()
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
AI_FALLBACK_URL: str = os.getenv("AI_FALLBACK_URL", "").strip()
AI_FALLBACK_KEY: str = os.getenv("AI_FALLBACK_KEY", "").strip()
AI_FALLBACK_MODEL: str = os.getenv("AI_FALLBACK_MODEL", "").strip()
CHECKPOINT_BASE_URL: str = os.getenv("CHECKPOINT_BASE_URL", "").strip()
CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:5180,https://biochar-predictor.vercel.app,https://boichar-predictor.vercel.app",
    ).split(",")
    if origin.strip()
]

# Screening assumptions, not laboratory constants or carbon-credit methodology.
# Screening assumptions only. Replace with independently verified local factors
# before using for carbon-credit or emissions claims.
BIOCHAR_CARBON_FRACTION: float = 0.70
STABLE_CARBON_FRACTION: float = 0.80
BURNING_CO2E_PER_DRY_KG: float = 1.50
BURNING_PM25_G_PER_DRY_KG: float = 0.90
BURNING_BLACK_CARBON_G_PER_DRY_KG: float = 0.04
PROCESS_EMISSIONS_KG_CO2E_PER_BIOCHAR_KG: float = 0.20
DEFAULT_CARBON_PRICE_INR_PER_TCO2E: float = 1200.0
CARBON_PRICE_MIN_INR_PER_TCO2E: float = 0.0
CARBON_PRICE_MAX_INR_PER_TCO2E: float = 100000.0
SOIL_TYPES: tuple[str, ...] = ("red", "black", "sandy", "loamy")

# ---------------------------------------------------------------------------
# Reference card
# ---------------------------------------------------------------------------
CARD_WIDTH_CM: float = 8.56     # standard ID-1 / bank-card width
CARD_HEIGHT_CM: float = 5.398   # adjusted height used in the paper (not ISO 7810)
CARD_ASPECT_RATIO: float = CARD_WIDTH_CM / CARD_HEIGHT_CM  # ≈ 1.586

# ---------------------------------------------------------------------------
# Crop bulk densities  [kg m⁻³]  – loose crop residue, not compacted
# ---------------------------------------------------------------------------
BULK_DENSITY: dict[str, float] = {
    "wheat":     65.0,
    "rice":      70.0,
    "maize":     55.0,
    "sugarcane": 120.0,
    "rice_husk": 100.0,
    "unknown":   75.0,
}

# ---------------------------------------------------------------------------
# Field defaults
# ---------------------------------------------------------------------------
DEFAULT_AREA_M2: float  = 1.0    # m²  – user-supplied in normal use
DEFAULT_HEIGHT_M: float = 0.08   # m   – stubble height (per-crop default)

HEIGHT_DEFAULTS: dict[str, float] = {
    "wheat":     0.08,
    "rice":      0.10,
    "maize":     0.12,
    "sugarcane": 0.14,
    "rice_husk": 0.05,
    "unknown":   0.09,
}

# Harvest-method calibration (cuts stubble height ambiguity from ±20% default down to ±5–12%)
HARVEST_CUT_METHODS: dict[str, dict[str, float | str]] = {
    "default":          {"height_mult": 1.0,  "uncertainty": 0.20, "label": "Uncalibrated crop default (±20%)"},
    "combine_standard": {"height_mult": 1.0,  "uncertainty": 0.12, "label": "Combine harvester standard cut (±12%)"},
    "combine_high_cut": {"height_mult": 1.5,  "uncertainty": 0.10, "label": "Combine high-cut standing stubble (±10%)"},
    "manual_sickle":    {"height_mult": 0.625,"uncertainty": 0.10, "label": "Manual sickle close cut (±10%)"},
    "mulched_flat":     {"height_mult": 0.45, "uncertainty": 0.10, "label": "Rotavator / mulched flat mat (±10%)"},
    "field_measured":   {"height_mult": 1.0,  "uncertainty": 0.05, "label": "Direct ruler / tape measurement (±5%)"},
}

# ---------------------------------------------------------------------------
# Pyrolysis formula coefficients (see services/pyrolysis.py for derivation note)
# ---------------------------------------------------------------------------
ALPHA: float = 0.42   # LCR coefficient in yield formula
BETA:  float = 0.18   # moisture-loss coefficient in yield formula

# ---------------------------------------------------------------------------
# Stoichiometric biochar N / P content & agronomic mineralization assumptions
# Based on typical slow-pyrolysis (~450-550 °C) straw/husk char analyses:
#   - Crop-specific residual total N (0.65-1.10 wt%) and P (0.12-0.28 wt%)
#   - First-season plant-available / leached-N retention synergy fraction
#   - Typical regional basal cereal demand: ~120 kg N/ha, ~26 kg P/ha
# ---------------------------------------------------------------------------
BIOCHAR_N_MASS_FRAC: dict[str, float] = {
    "wheat":     0.0080,  # ~0.80 wt% N in wheat-straw biochar
    "rice":      0.0095,  # ~0.95 wt% N in paddy-straw biochar
    "maize":     0.0085,  # ~0.85 wt% N in maize-stover biochar
    "sugarcane": 0.0070,  # ~0.70 wt% N in cane-trash biochar
    "rice_husk": 0.0055,  # ~0.55 wt% N in silica-rich husk char
    "unknown":   0.0075,
}
BIOCHAR_P_MASS_FRAC: dict[str, float] = {
    "wheat":     0.0018,  # ~0.18 wt% P in wheat-straw biochar
    "rice":      0.0022,  # ~0.22 wt% P in rice-straw biochar
    "maize":     0.0020,  # ~0.20 wt% P in maize-stover biochar
    "sugarcane": 0.0016,  # ~0.16 wt% P in cane-trash biochar
    "rice_husk": 0.0014,  # ~0.14 wt% P in rice-husk biochar
    "unknown":   0.0018,
}
N_PLANT_AVAIL_EFFICIENCY: float = 0.35   # direct mineral N + NH4/NO3 retention synergy
P_PLANT_AVAIL_EFFICIENCY: float = 0.45   # citrate-soluble labile ash-P fraction
REGIONAL_N_DEMAND_KG_PER_M2: float = 0.0120   # 120 kg N / ha
REGIONAL_P_DEMAND_KG_PER_M2: float = 0.0026   # 26 kg P / ha (~60 kg P2O5 / ha)

# Legacy constants retained for backward compatibility with config imports
OMEGA: float = 0.25
PSI:   float = 0.08

# x100 factor converts fractional offset to percentage points.
# Caps prevent physically unreasonable values.
OFFSET_PCT_FACTOR: float = 100.0
N_OFFSET_CAP_PCT:  float = 60.0   # maximum N-offset reported (%)
P_OFFSET_CAP_PCT:  float = 50.0   # maximum P-offset reported (%)

# ---------------------------------------------------------------------------
# C:N / LCR threshold for legume rotation flag
# ---------------------------------------------------------------------------
LCR_THRESHOLD: float = 1.4

# ---------------------------------------------------------------------------
# Spectral bands – 31 bands, 400 to 1000 nm in 20 nm steps
# 970 nm is NOT a band centre; use 960 and 980 nm and interpolate.
# ---------------------------------------------------------------------------
BAND_LIST_NM: List[int] = list(range(400, 1001, 20))   # 400,420,...,1000
NUM_BANDS: int = len(BAND_LIST_NM)                      # 31 bands
WATER_BAND_960_IDX: int = BAND_LIST_NM.index(960)
WATER_BAND_980_IDX: int = BAND_LIST_NM.index(980)
LIGNIN_BAND_680_IDX: int = BAND_LIST_NM.index(680)

# ---------------------------------------------------------------------------
# Monte-Carlo uncertainty
# ---------------------------------------------------------------------------
MC_SEED: int  = 42
MC_SAMPLES: int = 1000

HEIGHT_REL_UNCERTAINTY: float = 0.20   # ±20 % on stubble height
MC_REL_UNCERTAINTY:     float = 0.10   # ±10 % on moisture content
LCR_REL_UNCERTAINTY:    float = 0.10   # ±10 % on LCR

# ---------------------------------------------------------------------------
# Random seeds
# ---------------------------------------------------------------------------
GLOBAL_SEED: int = 42

# ---------------------------------------------------------------------------
# Model versions (updated at export time)
# ---------------------------------------------------------------------------
SEG_MODEL_VERSION:     str = "resnet50-unet-residue-v2"
SPECTRAL_MODEL_VERSION: str = "spectral-gan-agrohsr-v2"
REGRESSION_MODEL_VERSION: str = "xgboost-zenodo13645157-v1"
