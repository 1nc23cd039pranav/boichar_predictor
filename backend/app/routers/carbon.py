"""
carbon.py - Standalone carbon impact screening calculator endpoint.
Separates stored biochar carbon, avoided open-burning emissions,
process emissions, and net climate benefit vs. burning.
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import BIOCHAR_CARBON_FRACTION, STABLE_CARBON_FRACTION
from app.db.database import get_db, init_db
from app.db.models import CarbonAssessment
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Carbon"])

# Screening emission factors (kg CO2e/kg dry, g PM2.5/kg dry, g BC/kg dry, g CH4/kg dry)
BURNING_EF = {
    "wheat":     {"co2e": 1.515, "pm25_g": 2.6,  "bc_g": 0.21, "ch4_g": 2.7},
    "rice":      {"co2e": 1.515, "pm25_g": 3.2,  "bc_g": 0.27, "ch4_g": 2.9},
    "maize":     {"co2e": 1.515, "pm25_g": 2.1,  "bc_g": 0.17, "ch4_g": 2.5},
    "sugarcane": {"co2e": 1.515, "pm25_g": 1.8,  "bc_g": 0.14, "ch4_g": 2.0},
    "rice_husk": {"co2e": 1.515, "pm25_g": 2.9,  "bc_g": 0.24, "ch4_g": 2.6},
    "unknown":   {"co2e": 1.515, "pm25_g": 2.5,  "bc_g": 0.20, "ch4_g": 2.5},
}

PYROLYSIS_EF_KG_CO2E_PER_KG_FEEDSTOCK = 0.08


class CarbonRequest(BaseModel):
    crop_type: str = Field("wheat", description="Crop type")
    dry_biomass_kg: float = Field(..., gt=0, description="Dry biomass mass in kg")
    biochar_yield_kg: Optional[float] = Field(None, gt=0, description="Biochar produced (kg) if known")
    biochar_yield_fraction: float = Field(0.28, ge=0.1, le=0.5, description="Biochar yield fraction (0.1-0.5)")
    carbon_price_inr_per_tco2e: float = Field(1200.0, ge=0.0, description="Carbon price (INR/tCO2e)")
    scenario: str = Field("pyrolysis_vs_burning", description="Comparison scenario")


class CarbonResponse(BaseModel):
    burning_co2e_kg: float
    burning_pm25_g: float
    burning_bc_g: float
    burning_ch4_kg: float
    pyrolysis_process_co2e_kg: float
    biochar_sequestered_co2e_kg: float
    net_carbon_removal_kg: float
    net_avoided_co2e_kg: float
    net_avoided_pm25_g: float
    net_avoided_bc_g: float
    carbon_value_inr: float
    carbon_value_low_inr: float
    carbon_value_high_inr: float
    biochar_yield_kg: float
    biochar_carbon_kg: float
    note: str = "Screening estimates using published emission factors. Not a certified MRV carbon-credit methodology."
    sequestration_note: str = "Applies 70% biochar C × 80% 100-yr permanence factor; lab verification required."


@router.post("/carbon-impact", response_model=CarbonResponse, summary="Carbon impact calculation")
def calculate_carbon_impact(
    req: CarbonRequest,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    crop = req.crop_type.lower() if req.crop_type.lower() in BURNING_EF else "unknown"
    ef = BURNING_EF[crop]

    dm = req.dry_biomass_kg
    burning_co2e = dm * ef["co2e"]
    burning_pm25_g = dm * ef["pm25_g"]
    burning_bc_g = dm * ef["bc_g"]
    burning_ch4_kg = dm * ef["ch4_g"] / 1000.0

    biochar_kg = req.biochar_yield_kg if req.biochar_yield_kg is not None else dm * req.biochar_yield_fraction
    biochar_c = biochar_kg * BIOCHAR_CARBON_FRACTION
    biochar_co2e_seq = biochar_c * STABLE_CARBON_FRACTION * (44.0 / 12.0)

    process_emissions = dm * PYROLYSIS_EF_KG_CO2E_PER_KG_FEEDSTOCK
    net_carbon_removal = max(0.0, biochar_co2e_seq - process_emissions)
    # Net climate mitigation vs open field burning = avoided burning + stored biochar carbon - process emissions
    net_mitigation_vs_burning = max(0.0, burning_co2e + biochar_co2e_seq - process_emissions)

    price = req.carbon_price_inr_per_tco2e
    carbon_value = (net_carbon_removal / 1000.0) * price
    carbon_low = carbon_value * 0.6
    carbon_high = carbon_value * 1.4

    resp = CarbonResponse(
        burning_co2e_kg=round(burning_co2e, 2),
        burning_pm25_g=round(burning_pm25_g, 1),
        burning_bc_g=round(burning_bc_g, 2),
        burning_ch4_kg=round(burning_ch4_kg, 3),
        pyrolysis_process_co2e_kg=round(process_emissions, 2),
        biochar_sequestered_co2e_kg=round(biochar_co2e_seq, 2),
        net_carbon_removal_kg=round(net_carbon_removal, 2),
        net_avoided_co2e_kg=round(net_mitigation_vs_burning, 2),
        net_avoided_pm25_g=round(burning_pm25_g, 1),
        net_avoided_bc_g=round(burning_bc_g, 2),
        carbon_value_inr=round(carbon_value, 0),
        carbon_value_low_inr=round(carbon_low, 0),
        carbon_value_high_inr=round(carbon_high, 0),
        biochar_yield_kg=round(biochar_kg, 2),
        biochar_carbon_kg=round(biochar_c, 2),
    )
    init_db()
    rec = CarbonAssessment(
        user_id=user["id"] if user else None,
        crop_type=crop,
        dry_biomass_kg=round(dm, 2),
        stored_co2e_kg=resp.biochar_sequestered_co2e_kg,
        net_avoided_co2e_kg=resp.net_avoided_co2e_kg,
        payload_json=json.dumps(resp.model_dump()),
    )
    db.add(rec)
    db.commit()
    return resp
