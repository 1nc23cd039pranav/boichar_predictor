"""
pyrolysis.py - Biochar yield estimation and soil-nutrient offset computation.

Formula (from the paper, Section 3):
    V_biomass = A_field * SCR * h_stubble          [m³]
    M_dry     = V_biomass * rho_crop * (1 - MC)   [kg]
    Y_biochar = M_dry * (alpha * LCR + beta * (1 - MC))  [kg]
    N_offset% = omega * ln(Y_biochar + 1) * 100,  capped at N_OFFSET_CAP_PCT
    P_offset% = psi   * Y_biochar * 100,           capped at P_OFFSET_CAP_PCT

NOTES (Section 0 disclosures)
------------------------------
- omega and psi have no stated derivation; they are configurable in config.py.
- The x100 factor converts the fractional offset to a percentage value.
- Caps (60 % N, 50 % P) are explicit config values.
- All outputs labelled "illustrative estimate, not an agronomic prescription."
- R² against synthetic "ground truth" is a self-consistency check only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np

from app.config import (
    ALPHA, BETA, BULK_DENSITY, DEFAULT_AREA_M2, DEFAULT_HEIGHT_M,
    HEIGHT_DEFAULTS, LCR_THRESHOLD,
    MC_SAMPLES, MC_SEED,
    HEIGHT_REL_UNCERTAINTY, MC_REL_UNCERTAINTY, LCR_REL_UNCERTAINTY,
    N_OFFSET_CAP_PCT, P_OFFSET_CAP_PCT, OFFSET_PCT_FACTOR,
    OMEGA, PSI,
    BIOCHAR_CARBON_FRACTION, STABLE_CARBON_FRACTION, BURNING_CO2E_PER_DRY_KG,
    BURNING_PM25_G_PER_DRY_KG, BURNING_BLACK_CARBON_G_PER_DRY_KG,
    PROCESS_EMISSIONS_KG_CO2E_PER_BIOCHAR_KG,
    DEFAULT_CARBON_PRICE_INR_PER_TCO2E,
)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class YieldRange:
    low:     float   # kg
    central: float   # kg
    high:    float   # kg


@dataclass
class PyrolysisOutput:
    volume_biomass_m3: float
    dry_mass_kg:       float
    biochar_yield:     YieldRange
    n_offset_pct:      float    # illustrative %
    p_offset_pct:      float    # illustrative %
    high_cn_flag:      bool     # LCR > LCR_THRESHOLD
    temperature_c:     float
    kiln_type:          str
    carbon_sequestered_kg_co2e: float
    avoided_burning_kg_co2e: float
    avoided_pm25_g: float
    avoided_black_carbon_g: float
    carbon_price_inr_per_tco2e: float
    carbon_income: YieldRange
    process_emissions_kg_co2e: float
    soil_dose_kg_per_acre: float


# ---------------------------------------------------------------------------
# Core formula (deterministic)
# ---------------------------------------------------------------------------

def _yield_formula(
    area_m2: float,
    scr:     float,
    height_m: float,
    rho_kg_m3: float,
    mc:      float,
    lcr:     float,
) -> tuple[float, float, float]:
    """
    Returns (volume_biomass_m3, dry_mass_kg, biochar_yield_kg).
    All inputs validated by the caller.
    """
    v_biomass = area_m2 * scr * height_m                       # m³
    m_dry     = v_biomass * rho_kg_m3 * (1.0 - mc)            # kg
    y_biochar = m_dry * (ALPHA * lcr + BETA * (1.0 - mc))      # kg
    return v_biomass, m_dry, y_biochar


def _offset(y_biochar_kg: float) -> tuple[float, float]:
    """
    Compute N and P offsets (%).
    N_offset% = omega * ln(Y + 1) * 100,  capped
    P_offset% = psi   * Y * 100,          capped
    """
    n_pct = min(OMEGA * math.log(y_biochar_kg + 1.0) * OFFSET_PCT_FACTOR, N_OFFSET_CAP_PCT)
    p_pct = min(PSI   * y_biochar_kg              * OFFSET_PCT_FACTOR, P_OFFSET_CAP_PCT)
    return n_pct, p_pct


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute_yield(
    crop:       str,
    scr:        float,
    mc:         float,
    lcr:        float,
    area_m2:    float   = DEFAULT_AREA_M2,
    height_m:   Optional[float] = None,
    temperature_c: float = 500.0,
    kiln_type: str = "retort",
    residue_density_kg_m3: Optional[float] = None,
    carbon_price_inr_per_tco2e: float = DEFAULT_CARBON_PRICE_INR_PER_TCO2E,
    soil_type: Optional[str] = None,
) -> PyrolysisOutput:
    """
    Estimate biochar yield and soil offsets for one field quadrant.

    Parameters
    ----------
    crop     : "wheat" | "rice" | "maize"
    scr      : Soil Cover Ratio in [0, 1]
    mc       : moisture content as a fraction in [0, 1)
    lcr      : Lignin-to-Cellulose Ratio (>0)
    area_m2  : field area in m²
    height_m : stubble height in m; falls back to per-crop default if None

    Returns
    -------
    PyrolysisOutput with central estimate and Monte-Carlo uncertainty bounds.
    """
    # ---- Input validation ----
    if not (0.0 <= scr <= 1.0):
        raise ValueError(f"SCR must be in [0, 1]; got {scr}")
    if not (0.0 <= mc < 1.0):
        raise ValueError(f"MC must be in [0, 1); got {mc}")
    if lcr <= 0.0:
        raise ValueError(f"LCR must be > 0; got {lcr}")
    crop_lower = crop.lower()
    if crop_lower not in BULK_DENSITY:
        raise ValueError(f"Unknown crop '{crop}'. Valid: {list(BULK_DENSITY)}")
    if not (300.0 <= temperature_c <= 800.0):
        raise ValueError("temperature_c must be between 300 and 800")
    if kiln_type not in {"retort", "kontiki", "batch"}:
        raise ValueError("kiln_type must be one of: retort, kontiki, batch")
    if residue_density_kg_m3 is not None and not (1.0 <= residue_density_kg_m3 <= 2000.0):
        raise ValueError("residue_density_kg_m3 must be between 1 and 2000")
    if not (0.0 <= carbon_price_inr_per_tco2e <= 100000.0):
        raise ValueError("carbon_price_inr_per_tco2e must be between 0 and 100000")

    rho    = residue_density_kg_m3 or BULK_DENSITY[crop_lower]
    h      = height_m if height_m is not None else HEIGHT_DEFAULTS.get(crop_lower, DEFAULT_HEIGHT_M)

    # ---- Central estimate ----
    v, m_dry, y_central = _yield_formula(area_m2, scr, h, rho, mc, lcr)
    temperature_factor = float(np.clip(1.0 + (temperature_c - 500.0) / 1000.0, 0.80, 1.20))
    kiln_factor = {"retort": 1.0, "kontiki": 0.85, "batch": 0.92}[kiln_type]
    y_central *= temperature_factor * kiln_factor
    n_pct, p_pct        = _offset(y_central)

    # ---- Monte-Carlo uncertainty (fixed seed) ----
    rng = np.random.default_rng(MC_SEED)
    h_samples   = rng.normal(h,   h   * HEIGHT_REL_UNCERTAINTY, MC_SAMPLES)
    mc_samples  = np.clip(rng.normal(mc,  mc  * MC_REL_UNCERTAINTY,  MC_SAMPLES), 0.0, 0.99)
    lcr_samples = np.clip(rng.normal(lcr, lcr * LCR_REL_UNCERTAINTY, MC_SAMPLES), 0.01, None)

    yields = np.array([
        _yield_formula(area_m2, scr, hs, rho, mcs, lcrs)[2] * temperature_factor * kiln_factor
        for hs, mcs, lcrs in zip(h_samples, mc_samples, lcr_samples)
    ])
    y_low  = float(np.percentile(yields, 10))
    y_high = float(np.percentile(yields, 90))

    high_cn_flag = lcr > LCR_THRESHOLD

    carbon_values = np.array([
        value * BIOCHAR_CARBON_FRACTION * STABLE_CARBON_FRACTION * (44.0 / 12.0)
        - value * PROCESS_EMISSIONS_KG_CO2E_PER_BIOCHAR_KG
        for value in (y_low, y_central, y_high)
    ])
    price = carbon_price_inr_per_tco2e
    soil_factor = {"red": 1.0, "black": 0.8, "sandy": 1.2, "loamy": 0.9}.get(soil_type or "loamy", 1.0)
    soil_dose = float(np.clip(y_central * 1000.0 * soil_factor, 0.0, 10000.0))
    return PyrolysisOutput(
        volume_biomass_m3=float(v),
        dry_mass_kg=float(m_dry),
        biochar_yield=YieldRange(low=y_low, central=float(y_central), high=y_high),
        n_offset_pct=float(n_pct),
        p_offset_pct=float(p_pct),
        high_cn_flag=high_cn_flag,
        temperature_c=float(temperature_c),
        kiln_type=kiln_type,
        carbon_sequestered_kg_co2e=float(
            y_central * BIOCHAR_CARBON_FRACTION * STABLE_CARBON_FRACTION * (44.0 / 12.0)
        ),
        avoided_burning_kg_co2e=float(m_dry * BURNING_CO2E_PER_DRY_KG),
        avoided_pm25_g=float(m_dry * BURNING_PM25_G_PER_DRY_KG),
        avoided_black_carbon_g=float(m_dry * BURNING_BLACK_CARBON_G_PER_DRY_KG),
        carbon_price_inr_per_tco2e=float(price),
        carbon_income=YieldRange(
            low=max(0.0, float(carbon_values[0]) / 1000.0 * price),
            central=max(0.0, float(carbon_values[1]) / 1000.0 * price),
            high=max(0.0, float(carbon_values[2]) / 1000.0 * price),
        ),
        process_emissions_kg_co2e=float(y_central * PROCESS_EMISSIONS_KG_CO2E_PER_BIOCHAR_KG),
        soil_dose_kg_per_acre=soil_dose,
    )
