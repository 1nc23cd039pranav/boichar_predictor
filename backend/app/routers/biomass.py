"""
biomass.py - Biomass estimation endpoint.
Uses literature-based Residue-to-Product Ratios (RPR) per crop type.
All outputs are estimates — clearly labeled.
"""
from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Optional

from app.db.database import get_db, init_db
from app.db.models import BiomassRecord
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Biomass"])

# Literature-based RPR values (Residue-to-Product Ratio)
# Sources: FAO, IPCC guidelines for crop residue management
RPR_TABLE = {
    "wheat":     {"rpr": 1.3,  "moisture_field": 0.15, "density_kg_m3": 70,  "heat_value_mj_kg": 15.0},
    "rice":      {"rpr": 1.4,  "moisture_field": 0.18, "density_kg_m3": 85,  "heat_value_mj_kg": 13.5},
    "maize":     {"rpr": 1.0,  "moisture_field": 0.12, "density_kg_m3": 110, "heat_value_mj_kg": 16.5},
    "sugarcane": {"rpr": 0.3,  "moisture_field": 0.50, "density_kg_m3": 150, "heat_value_mj_kg": 10.5},
    "rice_husk": {"rpr": 0.23, "moisture_field": 0.12, "density_kg_m3": 100, "heat_value_mj_kg": 12.0},
    "unknown":   {"rpr": 1.0,  "moisture_field": 0.15, "density_kg_m3": 90,  "heat_value_mj_kg": 14.0},
}

# Average crop yields by region (tonnes/ha) — used as default if not provided
DEFAULT_YIELD_T_HA = {
    "wheat": 3.4, "rice": 4.1, "maize": 2.8,
    "sugarcane": 70.0, "rice_husk": 4.1, "unknown": 3.0,
}


class BiomassRequest(BaseModel):
    crop_type: str = Field(..., description="Crop type: wheat|rice|maize|sugarcane|rice_husk|unknown")
    field_area_ha: float = Field(..., gt=0, description="Field area in hectares")
    crop_yield_t_ha: Optional[float] = Field(None, gt=0, description="Crop yield in t/ha (uses regional default if not provided)")
    residue_coverage_pct: float = Field(80.0, ge=0, le=100, description="% of field covered by residue")
    moisture_pct: Optional[float] = Field(None, ge=0, le=95, description="Measured moisture % (uses field-moist default if not provided)")
    collection_efficiency_pct: float = Field(70.0, ge=0, le=100, description="Collection efficiency %")
    fresh_biomass_override_t: Optional[float] = Field(None, gt=0, description="Optional directly weighed fresh residue (t)")
    include_energy: bool = Field(True, description="Include energy content estimation")


class BiomassResponse(BaseModel):
    crop_type: str
    field_area_ha: float
    crop_yield_t_ha: float
    fresh_biomass_t: float
    dry_biomass_t: float
    collectable_dry_t: float
    estimated_biochar_potential_t: float = 0.0
    moisture_pct: float
    rpr_used: float
    collection_efficiency_pct: float
    energy_content_gj: Optional[float] = None
    # Uncertainty ranges (±20% RPR uncertainty)
    fresh_biomass_low_t: float = 0.0
    fresh_biomass_high_t: float = 0.0
    dry_biomass_low_t: float = 0.0
    dry_biomass_high_t: float = 0.0
    collectable_low_t: float = 0.0
    collectable_high_t: float = 0.0
    # Metadata
    rpr_source: str = "FAO/IPCC literature values"
    note: str = "Estimates based on literature RPR values. Field measurements recommended for precision."
    moisture_source: str = ""


@router.post("/biomass", response_model=BiomassResponse, summary="Estimate field biomass")
def estimate_biomass(
    req: BiomassRequest,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    crop = req.crop_type.lower() if req.crop_type.lower() in RPR_TABLE else "unknown"
    params = RPR_TABLE[crop]

    rpr = params["rpr"]
    # Moisture as fraction
    mc_frac = (req.moisture_pct / 100.0) if req.moisture_pct is not None else params["moisture_field"]
    moisture_source = "user-provided" if req.moisture_pct is not None else "field-moist literature default"

    crop_yield = req.crop_yield_t_ha if req.crop_yield_t_ha else DEFAULT_YIELD_T_HA.get(crop, 3.0)
    coverage = req.residue_coverage_pct / 100.0
    collection_eff = req.collection_efficiency_pct / 100.0

    # Fresh biomass (tonnes)
    fresh = (
        req.fresh_biomass_override_t
        if req.fresh_biomass_override_t is not None
        else crop_yield * rpr * req.field_area_ha * coverage
    )
    # Dry biomass
    dry = fresh * (1.0 - mc_frac)
    # Collectable
    collectable = dry * collection_eff
    biochar_potential = collectable * 0.30  # screening 30% slow pyrolysis char conversion

    # ±20% RPR uncertainty
    fresh_low = fresh * 0.80
    fresh_high = fresh * 1.20
    dry_low = fresh_low * (1.0 - mc_frac)
    dry_high = fresh_high * (1.0 - mc_frac)
    coll_low = dry_low * collection_eff
    coll_high = dry_high * collection_eff

    energy_gj = None
    if req.include_energy:
        hv = params["heat_value_mj_kg"]
        energy_gj = round(collectable * 1000 * hv / 1000, 2)  # GJ

    resp = BiomassResponse(
        crop_type=crop,
        field_area_ha=req.field_area_ha,
        crop_yield_t_ha=round(crop_yield, 2),
        fresh_biomass_t=round(fresh, 3),
        dry_biomass_t=round(dry, 3),
        collectable_dry_t=round(collectable, 3),
        estimated_biochar_potential_t=round(biochar_potential, 3),
        moisture_pct=round(mc_frac * 100, 1),
        rpr_used=rpr,
        collection_efficiency_pct=req.collection_efficiency_pct,
        energy_content_gj=energy_gj,
        fresh_biomass_low_t=round(fresh_low, 3),
        fresh_biomass_high_t=round(fresh_high, 3),
        dry_biomass_low_t=round(dry_low, 3),
        dry_biomass_high_t=round(dry_high, 3),
        collectable_low_t=round(coll_low, 3),
        collectable_high_t=round(coll_high, 3),
        moisture_source=moisture_source,
    )
    init_db()
    rec = BiomassRecord(
        user_id=user["id"] if user else None,
        crop_type=crop,
        field_area_ha=req.field_area_ha,
        fresh_biomass_t=resp.fresh_biomass_t,
        dry_biomass_t=resp.dry_biomass_t,
        collectable_dry_t=resp.collectable_dry_t,
        payload_json=json.dumps(resp.model_dump()),
    )
    db.add(rec)
    db.commit()
    return resp
