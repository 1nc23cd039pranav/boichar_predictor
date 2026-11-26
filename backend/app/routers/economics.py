"""
economics.py - Economic feasibility analysis for biochar production.
Calculations are based on published techno-economic literature ranges.
All outputs clearly labeled as estimates.
"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Optional, Dict

router = APIRouter(prefix="/api", tags=["Economics"])

# Default cost and revenue assumptions (INR, 2024 values)
DEFAULTS = {
    "kiln_cost_inr": {
        "retort":  80_000,
        "kontiki": 25_000,
        "batch":   15_000,
    },
    "kiln_life_years": {"retort": 10, "kontiki": 5, "batch": 3},
    "labor_cost_inr_per_day": 400,
    "labor_days_per_tonne": 2.5,
    "transport_cost_inr_per_tonne": 800,
    "feedstock_cost_inr_per_tonne": 500,  # collection cost only
    "biochar_price_inr_per_tonne": 15_000,
    "carbon_price_inr_per_tco2e": 1_200,
    "biochar_sequestration_tco2e_per_tonne": 2.8,  # ~80% C × 3.67 CO2/C
    "heat_value_mj_per_tonne_syngas": 500,
    "processing_cost_inr_per_tonne": 450,
    "energy_cost_inr_per_batch": 300,
    "packaging_cost_inr_per_tonne": 350,
}


class EconomicsScenario(BaseModel):
    name: str
    revenue_inr: float
    cost_inr: float
    net_profit_inr: float
    roi_pct: float
    payback_years: Optional[float]


class EconomicsRequest(BaseModel):
    biochar_yield_kg: float = Field(..., gt=0, description="Biochar produced (kg)")
    feedstock_dry_kg: float = Field(..., gt=0, description="Dry feedstock input (kg)")
    kiln_type: str = Field("retort", description="retort | kontiki | batch")
    kiln_cost_inr: Optional[float] = Field(None, description="Custom kiln capital cost (INR)")
    kiln_life_years: Optional[int] = Field(None, description="Kiln lifespan (years)")
    labor_days: Optional[float] = Field(None, description="Labor days for this batch")
    transport_km: float = Field(10.0, ge=0, description="Transport distance km")
    biochar_price_inr_per_tonne: Optional[float] = Field(None, description="Market price of biochar (INR/tonne)")
    carbon_price_inr_per_tco2e: Optional[float] = Field(None, description="Carbon credit price (INR/tCO2e)")
    processing_cost_inr_per_tonne: Optional[float] = Field(None, ge=0, description="Shredding/drying prep cost (INR/t feedstock)")
    energy_cost_inr_per_batch: Optional[float] = Field(None, ge=0, description="Ignition/auxiliary energy cost (INR/batch)")
    packaging_cost_inr_per_tonne: Optional[float] = Field(None, ge=0, description="Bagging/packaging cost (INR/t biochar)")
    include_carbon_credits: bool = Field(True)
    include_syngas_energy: bool = Field(False)
    batches_per_year: int = Field(12, ge=1, le=365)


class EconomicsResponse(BaseModel):
    # Inputs used
    biochar_yield_kg: float
    feedstock_dry_kg: float
    kiln_type: str
    batches_per_year: int
    # Costs
    capital_cost_inr: float
    annual_capital_charge_inr: float
    labor_cost_inr: float
    transport_cost_inr: float
    feedstock_collection_cost_inr: float
    processing_cost_inr: float = 0.0
    energy_cost_inr: float = 0.0
    packaging_cost_inr: float = 0.0
    total_cost_per_batch_inr: float
    total_cost_per_tonne_biochar_inr: float
    break_even_price_inr_per_kg: float = 0.0
    # Revenue
    biochar_revenue_inr: float
    carbon_credit_revenue_inr: float
    syngas_value_inr: float
    total_revenue_per_batch_inr: float
    # Profit
    net_profit_per_batch_inr: float
    net_profit_per_tonne_biochar_inr: float
    annual_net_profit_inr: float
    payback_years: Optional[float]
    roi_pct: float
    # Carbon metrics
    carbon_sequestered_tco2e: float
    # Ranges & Multi-scenario modeling
    revenue_low_inr: float
    revenue_high_inr: float
    profit_low_inr: float
    profit_high_inr: float
    scenarios: list[EconomicsScenario] = Field(default_factory=list)
    # Metadata
    note: str = "All economic values are screening estimates. Market prices vary by region."
    carbon_note: str = "Carbon credit values assume sequestration factor of 2.8 tCO2e/t biochar. Not certified credits."


@router.post("/economics", response_model=EconomicsResponse, summary="Economic feasibility analysis")
def analyze_economics(req: EconomicsRequest):
    kiln = req.kiln_type if req.kiln_type in DEFAULTS["kiln_cost_inr"] else "retort"
    kiln_cost = req.kiln_cost_inr if req.kiln_cost_inr else DEFAULTS["kiln_cost_inr"][kiln]
    kiln_life = req.kiln_life_years if req.kiln_life_years else DEFAULTS["kiln_life_years"][kiln]
    biochar_price = req.biochar_price_inr_per_tonne if req.biochar_price_inr_per_tonne else DEFAULTS["biochar_price_inr_per_tonne"]
    carbon_price = req.carbon_price_inr_per_tco2e if req.carbon_price_inr_per_tco2e else DEFAULTS["carbon_price_inr_per_tco2e"]

    biochar_t = req.biochar_yield_kg / 1000.0
    feedstock_t = req.feedstock_dry_kg / 1000.0

    # --- Costs ---
    annual_capital = kiln_cost / kiln_life
    batch_capital = annual_capital / req.batches_per_year

    labor_days = req.labor_days if req.labor_days else DEFAULTS["labor_days_per_tonne"] * feedstock_t
    labor_cost = labor_days * DEFAULTS["labor_cost_inr_per_day"]

    transport_cost = req.transport_km * feedstock_t * 80  # INR/km/tonne ≈ 80
    feedstock_cost = feedstock_t * DEFAULTS["feedstock_cost_inr_per_tonne"]
    proc_rate = (
        req.processing_cost_inr_per_tonne
        if req.processing_cost_inr_per_tonne is not None
        else DEFAULTS["processing_cost_inr_per_tonne"]
    )
    processing_cost = feedstock_t * proc_rate
    energy_cost = (
        req.energy_cost_inr_per_batch
        if req.energy_cost_inr_per_batch is not None
        else DEFAULTS["energy_cost_inr_per_batch"]
    )
    pack_rate = (
        req.packaging_cost_inr_per_tonne
        if req.packaging_cost_inr_per_tonne is not None
        else DEFAULTS["packaging_cost_inr_per_tonne"]
    )
    packaging_cost = biochar_t * pack_rate

    total_cost = (
        batch_capital
        + labor_cost
        + transport_cost
        + feedstock_cost
        + processing_cost
        + energy_cost
        + packaging_cost
    )
    break_even_per_kg = total_cost / req.biochar_yield_kg if req.biochar_yield_kg > 0 else 0.0

    # --- Revenue ---
    biochar_revenue = biochar_t * biochar_price

    carbon_seq = biochar_t * DEFAULTS["biochar_sequestration_tco2e_per_tonne"]
    carbon_revenue = carbon_seq * carbon_price if req.include_carbon_credits else 0.0

    # Syngas: ~25% of feedstock energy converted, sold at ~2 INR/MJ
    syngas_value = 0.0
    if req.include_syngas_energy:
        syngas_mj = feedstock_t * DEFAULTS["heat_value_mj_per_tonne_syngas"] * 0.25
        syngas_value = syngas_mj * 2.0

    total_revenue = biochar_revenue + carbon_revenue + syngas_value

    # --- Profit ---
    net_profit = total_revenue - total_cost
    annual_profit = net_profit * req.batches_per_year
    per_tonne_profit = net_profit / biochar_t if biochar_t > 0 else 0
    per_tonne_cost = total_cost / biochar_t if biochar_t > 0 else 0

    # Payback
    payback = kiln_cost / annual_profit if annual_profit > 0 else None

    # ROI
    roi = (annual_profit / kiln_cost * 100) if kiln_cost > 0 else 0

    # Ranges (±25% biochar price uncertainty)
    rev_low = (biochar_t * biochar_price * 0.75) + carbon_revenue
    rev_high = (biochar_t * biochar_price * 1.25) + carbon_revenue
    profit_low = rev_low - total_cost
    profit_high = rev_high - total_cost

    def _build_scenario(name: str, price_mult: float, cost_mult: float, carbon_mult: float) -> EconomicsScenario:
        s_rev = (biochar_t * biochar_price * price_mult) + (carbon_revenue * carbon_mult) + syngas_value
        s_cost = total_cost * cost_mult
        s_net = s_rev - s_cost
        s_ann = s_net * req.batches_per_year
        s_pb = kiln_cost / s_ann if s_ann > 0 else None
        s_roi = (s_ann / kiln_cost * 100.0) if kiln_cost > 0 else 0.0
        return EconomicsScenario(
            name=name,
            revenue_inr=round(s_rev, 0),
            cost_inr=round(s_cost, 0),
            net_profit_inr=round(s_net, 0),
            roi_pct=round(s_roi, 1),
            payback_years=round(s_pb, 1) if s_pb else None,
        )

    scenarios = [
        _build_scenario("Conservative", 0.75, 1.15, 0.0),
        _build_scenario("Expected", 1.0, 1.0, 1.0),
        _build_scenario("Optimistic", 1.25, 0.90, 1.15),
    ]

    return EconomicsResponse(
        biochar_yield_kg=req.biochar_yield_kg,
        feedstock_dry_kg=req.feedstock_dry_kg,
        kiln_type=kiln,
        batches_per_year=req.batches_per_year,
        capital_cost_inr=round(kiln_cost, 0),
        annual_capital_charge_inr=round(annual_capital, 0),
        labor_cost_inr=round(labor_cost, 0),
        transport_cost_inr=round(transport_cost, 0),
        feedstock_collection_cost_inr=round(feedstock_cost, 0),
        processing_cost_inr=round(processing_cost, 0),
        energy_cost_inr=round(energy_cost, 0),
        packaging_cost_inr=round(packaging_cost, 0),
        total_cost_per_batch_inr=round(total_cost, 0),
        total_cost_per_tonne_biochar_inr=round(per_tonne_cost, 0),
        break_even_price_inr_per_kg=round(break_even_per_kg, 2),
        biochar_revenue_inr=round(biochar_revenue, 0),
        carbon_credit_revenue_inr=round(carbon_revenue, 0),
        syngas_value_inr=round(syngas_value, 0),
        total_revenue_per_batch_inr=round(total_revenue, 0),
        net_profit_per_batch_inr=round(net_profit, 0),
        net_profit_per_tonne_biochar_inr=round(per_tonne_profit, 0),
        annual_net_profit_inr=round(annual_profit, 0),
        payback_years=round(payback, 1) if payback else None,
        roi_pct=round(roi, 1),
        carbon_sequestered_tco2e=round(carbon_seq, 3),
        revenue_low_inr=round(rev_low, 0),
        revenue_high_inr=round(rev_high, 0),
        profit_low_inr=round(profit_low, 0),
        profit_high_inr=round(profit_high, 0),
        scenarios=scenarios,
    )
