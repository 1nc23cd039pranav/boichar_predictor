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
CHECKPOINT_DIR: Path = ROOT_DIR / "checkpoints"
DATA_DIR: Path = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH: Path = Path(os.getenv("DATABASE_PATH", str(DATA_DIR / "analysis.sqlite3")))

# ---------------------------------------------------------------------------
# Environment / API
# ---------------------------------------------------------------------------
load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:5180",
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

# ---------------------------------------------------------------------------
# Pyrolysis formula coefficients (see services/pyrolysis.py for derivation note)
# ---------------------------------------------------------------------------
ALPHA: float = 0.42   # LCR coefficient in yield formula
BETA:  float = 0.18   # moisture-loss coefficient in yield formula

# ---------------------------------------------------------------------------
# Soil-nutrient offset constants
# NOTE: omega and psi have no stated derivation in the paper.
#       They are exposed here so users can adjust them.
#       All computed offsets are labelled "illustrative estimate".
# ---------------------------------------------------------------------------
OMEGA: float = 0.25   # N-offset coefficient
PSI:   float = 0.08   # P-offset coefficient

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
SEG_MODEL_VERSION:     str = "cropandweed-vegetation-proxy-v1"
SPECTRAL_MODEL_VERSION: str = "placeholder-v0"
REGRESSION_MODEL_VERSION: str = "placeholder-v0"
