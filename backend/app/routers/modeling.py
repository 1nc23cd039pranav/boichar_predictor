"""
modeling.py - Phases 5, 6, 7 & 8 endpoints:
  - Phase 5: Biochar Yield Prediction + Feature Attributions (/api/predict-biochar)
  - Phase 6: Virtual Pyrolysis Simulator + Scenario Persistence (/api/simulate, /api/simulations)
  - Phase 7: Optuna Process Optimization Engine (/api/optimize, /api/optimizations)
  - Phase 8: Biochar Quality Estimation + Manual Lab Entry (/api/quality/estimate, /api/quality/lab, /api/quality)
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import numpy as np
import optuna
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import CHECKPOINT_DIR
from app.db.database import get_db, init_db
from app.db.models import OptimizationRun, PyrolysisSimulation, QualityAssessment
from app.routers.auth import get_current_user

optuna.logging.set_verbosity(optuna.logging.WARNING)
router = APIRouter(prefix="/api", tags=["Pyrolysis Modeling & Optimization"])

LAB_MODEL_PATH = CHECKPOINT_DIR / "biochar_yield_xgb.joblib"

# Literature screening baseline profiles by feedstock (% dry basis & empirical response coefficients)
FEEDSTOCK_PROFILES: dict[str, dict[str, float]] = {
    "wheat_straw":     {"lignin_idx": 0.21, "ash": 6.5,  "base_yield": 31.0, "temp_slope": -0.026, "cost_inr_kg": 1.2},
    "rice_straw":      {"lignin_idx": 0.16, "ash": 14.5, "base_yield": 33.5, "temp_slope": -0.022, "cost_inr_kg": 1.0},
    "maize_stover":    {"lignin_idx": 0.20, "ash": 5.8,  "base_yield": 30.0, "temp_slope": -0.025, "cost_inr_kg": 1.3},
    "sugarcane_trash": {"lignin_idx": 0.23, "ash": 7.2,  "base_yield": 32.0, "temp_slope": -0.024, "cost_inr_kg": 1.1},
    "rice_husk":       {"lignin_idx": 0.24, "ash": 18.0, "base_yield": 38.0, "temp_slope": -0.020, "cost_inr_kg": 0.9},
    "other_residue":   {"lignin_idx": 0.19, "ash": 7.5,  "base_yield": 29.5, "temp_slope": -0.025, "cost_inr_kg": 1.4},
}


def _normalize_feedstock(raw: str) -> str:
    clean = raw.strip().lower().replace(" ", "_")
    aliases = {"wheat": "wheat_straw", "rice": "rice_straw", "maize": "maize_stover", "sugarcane": "sugarcane_trash", "unknown": "other_residue"}
    mapped = aliases.get(clean, clean)
    return mapped if mapped in FEEDSTOCK_PROFILES else "other_residue"


def _empirical_yield_pct(
    feedstock_type: str,
    temperature_c: float,
    residence_time_min: float,
    heating_rate_c_min: float,
    moisture_pct: float,
    ash_pct: Optional[float] = None,
    fixed_carbon_pct: Optional[float] = None,
    kiln_type: str = "retort",
) -> float:
    """
    Transparent literature-inspired empirical yield baseline (300–800 °C).
    Strictly labeled as a mathematical baseline unless a trained lab model exists.
    """
    p = FEEDSTOCK_PROFILES[_normalize_feedstock(feedstock_type)]
    ash = ash_pct if ash_pct is not None else p["ash"]
    fc_bonus = ((fixed_carbon_pct - 17.0) * 0.18) if fixed_carbon_pct is not None else 0.0

    # Higher pyrolysis temp drives devolatilization (lower solid char mass %, higher C purity)
    temp_delta = temperature_c - 450.0
    temp_effect = temp_delta * p["temp_slope"]
    res_effect = -1.6 * math.log1p(max(0.0, residence_time_min - 20.0) / 30.0)
    rate_effect = -0.08 * max(0.0, heating_rate_c_min - 10.0)
    moist_penalty = -0.11 * max(0.0, moisture_pct - 12.0)
    ash_contribution = (ash - p["ash"]) * 0.25
    kiln_factor = {"retort": 1.0, "kontiki": 0.88, "batch": 0.93}.get(kiln_type, 1.0)

    pct = (p["base_yield"] + temp_effect + res_effect + rate_effect + moist_penalty + ash_contribution + fc_bonus) * kiln_factor
    return float(np.clip(pct, 12.0, 58.0))


def _load_lab_model():
    if not LAB_MODEL_PATH.exists():
        return None
    try:
        return joblib.load(LAB_MODEL_PATH)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Phase 5: Biochar Yield Predictor (+ SHAP / Sensitivity Attribution)
# ---------------------------------------------------------------------------
class YieldPredictRequest(BaseModel):
    feedstock_type: str = Field("wheat_straw")
    dry_mass_kg: float = Field(1000.0, gt=0, le=1_000_000)
    moisture_pct: float = Field(15.0, ge=0, le=85)
    ash_pct: Optional[float] = Field(None, ge=0, le=50)
    volatile_matter_pct: Optional[float] = Field(None, ge=10, le=95)
    fixed_carbon_pct: Optional[float] = Field(None, ge=5, le=60)
    carbon_pct: Optional[float] = Field(None, ge=20, le=70)
    temperature_c: float = Field(500.0, ge=250, le=900)
    residence_time_min: float = Field(60.0, ge=5, le=360)
    heating_rate_c_min: float = Field(10.0, ge=1, le=100)


@router.post("/predict-biochar", summary="Phase 5: Biochar yield prediction & feature attribution")
def predict_biochar_yield(req: YieldPredictRequest):
    warnings: list[str] = []
    if req.temperature_c < 300 or req.temperature_c > 800:
        warnings.append("Pyrolysis temperature falls outside standard slow-pyrolysis domain (300–800 °C); extrapolation warning applies.")
    if req.moisture_pct > 40:
        warnings.append("Feedstock moisture >40% typically requires pre-drying before efficient pyrolysis.")

    bundle = _load_lab_model()
    fs_key = _normalize_feedstock(req.feedstock_type)

    if bundle is not None:
        import pandas as pd
        row = pd.DataFrame([{
            "feedstock_type": fs_key,
            "dry_mass_kg": req.dry_mass_kg,
            "moisture_pct": req.moisture_pct,
            "ash_pct": req.ash_pct,
            "volatile_matter_pct": req.volatile_matter_pct,
            "fixed_carbon_pct": req.fixed_carbon_pct,
            "carbon_pct": req.carbon_pct,
            "temperature_c": req.temperature_c,
            "residence_time_min": req.residence_time_min,
            "heating_rate_c_min": req.heating_rate_c_min,
        }])
        yield_pct = float(np.clip(bundle["pipeline"].predict(row)[0], 5.0, 75.0))
        source_type = "ml_predicted"
        model_used = f"{bundle['model_name']} (trained on {bundle.get('dataset_doi', 'lab dataset')})"
        uncertainty_pct = 2.7

        # Exact native TreeSHAP attribution for this sample when XGBoost is selected
        contributions: list[dict] = []
        try:
            prep = bundle["pipeline"].named_steps["prep"]
            est = bundle["pipeline"].named_steps["model"]
            X_row = prep.transform(row)
            if hasattr(X_row, "toarray"):
                X_row = X_row.toarray()
            if bundle["model_name"] == "xgboost":
                import xgboost as xgb
                raw_contrib = est.get_booster().predict(xgb.DMatrix(X_row), pred_contrib=True)[0, :-1]
                feat_names = list(prep.get_feature_names_out())
                label_map = {
                    "num__temperature_c": ("Pyrolysis Temperature (°C)", req.temperature_c),
                    "num__residence_time_min": ("Residence Time (min)", req.residence_time_min),
                    "num__heating_rate_c_min": ("Heating Rate (°C/min)", req.heating_rate_c_min),
                    "num__moisture_pct": ("Feedstock Moisture (%)", req.moisture_pct),
                    "num__ash_pct": ("Ash Content (%)", req.ash_pct),
                    "num__volatile_matter_pct": ("Volatile Matter (%)", req.volatile_matter_pct),
                    "num__fixed_carbon_pct": ("Fixed Carbon (%)", req.fixed_carbon_pct),
                    "num__carbon_pct": ("Elemental Carbon (%)", req.carbon_pct),
                    "num__dry_mass_kg": ("Dry Feedstock Mass (kg)", req.dry_mass_kg),
                }
                for fname, sval in zip(feat_names, raw_contrib):
                    if fname in label_map:
                        pretty, raw_v = label_map[fname]
                        contributions.append({"feature": pretty, "value": raw_v, "impact_pct": round(float(sval), 2)})
                feedstock_sum = float(sum(s for fn, s in zip(feat_names, raw_contrib) if fn.startswith("cat__")))
                contributions.append({"feature": "Feedstock Composition (species)", "value": fs_key, "impact_pct": round(feedstock_sum, 2)})
        except Exception:
            contributions = []
    else:
        yield_pct = _empirical_yield_pct(
            fs_key, req.temperature_c, req.residence_time_min, req.heating_rate_c_min,
            req.moisture_pct, req.ash_pct, req.fixed_carbon_pct,
        )
        source_type = "mathematical_estimate"
        model_used = "literature-empirical-baseline (awaiting lab CSV for ML XGBoost)"
        uncertainty_pct = 5.0
        contributions = []

    biochar_kg = req.dry_mass_kg * (yield_pct / 100.0)

    if not contributions:
        baseline_pct = _empirical_yield_pct(fs_key, 500.0, 60.0, 10.0, 15.0)
        contributions = [
            {
                "feature": "Pyrolysis Temperature (°C)",
                "value": req.temperature_c,
                "impact_pct": round(_empirical_yield_pct(fs_key, req.temperature_c, 60.0, 10.0, 15.0) - baseline_pct, 2),
            },
            {
                "feature": "Feedstock Moisture (%)",
                "value": req.moisture_pct,
                "impact_pct": round(_empirical_yield_pct(fs_key, 500.0, 60.0, 10.0, req.moisture_pct) - baseline_pct, 2),
            },
            {
                "feature": "Residence Time (min)",
                "value": req.residence_time_min,
                "impact_pct": round(_empirical_yield_pct(fs_key, 500.0, req.residence_time_min, 10.0, 15.0) - baseline_pct, 2),
            },
            {
                "feature": "Heating Rate (°C/min)",
                "value": req.heating_rate_c_min,
                "impact_pct": round(_empirical_yield_pct(fs_key, 500.0, 60.0, req.heating_rate_c_min, 15.0) - baseline_pct, 2),
            },
        ]

    return {
        "feedstock_type": fs_key,
        "source_type": source_type,
        "model_used": model_used,
        "lab_ml_ready": bundle is not None,
        "predicted_yield_pct": round(yield_pct, 2),
        "estimated_biochar_kg": round(biochar_kg, 2),
        "yield_low_kg": round(req.dry_mass_kg * max(5.0, yield_pct - uncertainty_pct) / 100.0, 2),
        "yield_high_kg": round(req.dry_mass_kg * min(75.0, yield_pct + uncertainty_pct) / 100.0, 2),
        "uncertainty_note": f"±{uncertainty_pct:.1f}% screening spread; real retort calibration recommended.",
        "feature_attributions": sorted(contributions, key=lambda c: abs(c["impact_pct"]), reverse=True),
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Phase 6: Virtual Pyrolysis Simulator
# ---------------------------------------------------------------------------
class SimulateRequest(BaseModel):
    name: str = Field("Scenario Run", min_length=1, max_length=120)
    feedstock_type: str = Field("wheat_straw")
    feedstock_kg: float = Field(1000.0, gt=0, le=500_000)
    moisture_pct: float = Field(15.0, ge=0, le=80)
    temperature_c: float = Field(500.0, ge=300, le=800)
    residence_time_min: float = Field(60.0, ge=5, le=300)
    heating_rate_c_min: float = Field(10.0, ge=1, le=80)
    kiln_type: str = Field("retort")
    save_scenario: bool = Field(False)


@router.post("/simulate", summary="Phase 6: Virtual pyrolysis scenario simulator")
def simulate_pyrolysis(
    req: SimulateRequest,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    fs_key = _normalize_feedstock(req.feedstock_type)
    scenarios_cfg = [
        ("Low Temperature (350 °C)", 350.0, "low_temp"),
        ("Medium Temperature (500 °C)", 500.0, "medium_temp"),
        ("High Temperature (650 °C)", 650.0, "high_temp"),
        (f"User Scenario ({req.temperature_c:.0f} °C)", req.temperature_c, "user_defined"),
    ]

    comparisons = []
    user_summary = None
    for label, temp, tag in scenarios_cfg:
        y_pct = _empirical_yield_pct(
            fs_key, temp, req.residence_time_min, req.heating_rate_c_min, req.moisture_pct, kiln_type=req.kiln_type
        )
        out_kg = req.feedstock_kg * (y_pct / 100.0)
        fixed_c_pct = float(np.clip(48.0 + (temp - 300.0) * 0.068, 45.0, 82.0))
        co2_seq_kg = out_kg * (fixed_c_pct / 100.0) * 0.80 * (44.0 / 12.0)
        entry = {
            "label": label,
            "tag": tag,
            "temperature_c": temp,
            "biochar_yield_pct": round(y_pct, 2),
            "biochar_output_kg": round(out_kg, 2),
            "estimated_fixed_c_pct": round(fixed_c_pct, 1),
            "potential_co2e_kg": round(co2_seq_kg, 2),
        }
        comparisons.append(entry)
        if tag == "user_defined":
            user_summary = entry

    curve = [
        {
            "temperature_c": t,
            "yield_pct": round(
                _empirical_yield_pct(
                    fs_key, float(t), req.residence_time_min, req.heating_rate_c_min, req.moisture_pct, kiln_type=req.kiln_type
                ),
                2,
            ),
            "fixed_c_pct": round(float(np.clip(48.0 + (t - 300.0) * 0.068, 45.0, 82.0)), 1),
        }
        for t in range(300, 801, 25)
    ]

    saved_id = None
    if req.save_scenario and user_summary:
        rec = PyrolysisSimulation(
            user_id=user["id"] if user else None,
            name=req.name,
            feedstock_type=fs_key,
            feedstock_kg=req.feedstock_kg,
            temperature_c=req.temperature_c,
            residence_time_min=req.residence_time_min,
            heating_rate_c_min=req.heating_rate_c_min,
            moisture_pct=req.moisture_pct,
            kiln_type=req.kiln_type,
            predicted_yield_pct=user_summary["biochar_yield_pct"],
            predicted_biochar_kg=user_summary["biochar_output_kg"],
            scenario_tag="user_defined",
            outputs_json=json.dumps({"user": user_summary, "comparisons": comparisons}),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        saved_id = rec.id

    return {
        "simulation_label": "Software Simulation — Not a physical reactor digital twin",
        "feedstock_type": fs_key,
        "user_result": user_summary,
        "scenarios": comparisons,
        "temperature_sweep": curve,
        "saved_id": saved_id,
    }


@router.get("/simulations", summary="List saved pyrolysis simulation scenarios")
def list_simulations(db: Session = Depends(get_db), user: Optional[dict] = Depends(get_current_user)):
    init_db()
    q = db.query(PyrolysisSimulation)
    if user:
        if user.get("role") != "admin":
            q = q.filter(PyrolysisSimulation.user_id == user["id"])
    else:
        q = q.filter(PyrolysisSimulation.user_id.is_(None))
    rows = q.order_by(PyrolysisSimulation.id.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "feedstock_type": r.feedstock_type,
            "feedstock_kg": r.feedstock_kg,
            "temperature_c": r.temperature_c,
            "residence_time_min": r.residence_time_min,
            "heating_rate_c_min": r.heating_rate_c_min,
            "moisture_pct": r.moisture_pct,
            "kiln_type": r.kiln_type,
            "predicted_yield_pct": r.predicted_yield_pct,
            "predicted_biochar_kg": r.predicted_biochar_kg,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Phase 7: Optuna Process Optimization Engine
# ---------------------------------------------------------------------------
class OptimizeRequest(BaseModel):
    feedstock_type: str = Field("wheat_straw")
    feedstock_kg: float = Field(1000.0, gt=0, le=500_000)
    moisture_pct: float = Field(15.0, ge=0, le=60)
    kiln_type: str = Field("retort")
    objective: str = Field("balanced", description="maximize_yield | maximize_stability | minimize_cost | balanced")
    n_trials: int = Field(40, ge=10, le=120)
    max_temp_c: float = Field(700.0, ge=350, le=800)


@router.post("/optimize", summary="Phase 7: Optuna pyrolysis parameter optimization")
def optimize_process(
    req: OptimizeRequest,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    fs_key = _normalize_feedstock(req.feedstock_type)
    p = FEEDSTOCK_PROFILES[fs_key]

    def _eval_candidate(temp_c: float, res_min: float, rate: float) -> tuple[float, float, float, float]:
        y_pct = _empirical_yield_pct(fs_key, temp_c, res_min, rate, req.moisture_pct, kiln_type=req.kiln_type)
        stability = float(np.clip((temp_c - 300.0) / 450.0, 0.1, 1.0))
        # Energy & duration cost scales linearly with temp elevation and residence hours
        energy_cost = req.feedstock_kg * (0.45 + 0.0022 * (temp_c - 300.0) + 0.008 * res_min)
        feed_cost = req.feedstock_kg * p["cost_inr_kg"]
        total_cost = feed_cost + energy_cost
        return y_pct, stability, total_cost, req.feedstock_kg * (y_pct / 100.0)

    def _objective_fn(trial: optuna.Trial) -> float:
        temp_c = trial.suggest_float("temperature_c", 350.0, req.max_temp_c)
        res_min = trial.suggest_float("residence_time_min", 20.0, 120.0)
        rate = trial.suggest_float("heating_rate_c_min", 5.0, 30.0)
        y_pct, stability, total_cost, _ = _eval_candidate(temp_c, res_min, rate)

        if req.objective == "maximize_yield":
            return y_pct
        if req.objective == "maximize_stability":
            return stability * 100.0 + 0.35 * y_pct
        if req.objective == "minimize_cost":
            return -total_cost / max(1.0, req.feedstock_kg) + 0.2 * y_pct
        # Balanced multi-criteria normalized score
        yield_norm = y_pct / 45.0
        cost_norm = total_cost / max(1.0, req.feedstock_kg * 3.0)
        return 0.50 * yield_norm + 0.35 * stability - 0.15 * cost_norm

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=42))
    study.optimize(_objective_fn, n_trials=req.n_trials)

    best = study.best_params
    opt_y_pct, opt_stab, opt_cost, opt_kg = _eval_candidate(
        best["temperature_c"], best["residence_time_min"], best["heating_rate_c_min"]
    )
    base_y_pct, base_stab, base_cost, base_kg = _eval_candidate(500.0, 60.0, 10.0)

    payload = {
        "solver": "Optuna TPE Sampler",
        "objective": req.objective,
        "feedstock_type": fs_key,
        "recommended_temperature_c": round(best["temperature_c"], 1),
        "recommended_residence_time_min": round(best["residence_time_min"], 1),
        "recommended_heating_rate_c_min": round(best["heating_rate_c_min"], 1),
        "expected_yield_pct": round(opt_y_pct, 2),
        "expected_biochar_kg": round(opt_kg, 2),
        "stability_index": round(opt_stab, 2),
        "estimated_cost_inr": round(opt_cost, 0),
        "baseline_comparison": {
            "baseline_temp_c": 500.0,
            "baseline_yield_pct": round(base_y_pct, 2),
            "baseline_biochar_kg": round(base_kg, 2),
            "baseline_cost_inr": round(base_cost, 0),
            "yield_delta_pct": round(opt_y_pct - base_y_pct, 2),
            "cost_delta_inr": round(opt_cost - base_cost, 0),
        },
        "constraints": f"Bounded search: Temp 350–{req.max_temp_c:.0f} °C, Time 20–120 min, Rate 5–30 °C/min.",
        "explanation": (
            f"Selected {best['temperature_c']:.0f} °C / {best['residence_time_min']:.0f} min to prioritize '{req.objective}' "
            "over the empirical pyrolysis response surface. Validate experimentally before industrial runs."
        ),
        "trial_history": [
            {"trial": t.number + 1, "score": round(float(t.value), 3), "temp_c": round(float(t.params["temperature_c"]), 1)}
            for t in study.trials[-15:]
            if t.value is not None
        ],
    }

    run = OptimizationRun(
        user_id=user["id"] if user else None,
        objective=req.objective,
        feedstock_type=fs_key,
        feedstock_kg=req.feedstock_kg,
        best_temp_c=payload["recommended_temperature_c"],
        best_residence_min=payload["recommended_residence_time_min"],
        best_heating_rate=payload["recommended_heating_rate_c_min"],
        expected_yield_pct=payload["expected_yield_pct"],
        estimated_cost_inr=payload["estimated_cost_inr"],
        result_json=json.dumps(payload),
    )
    db.add(run)
    db.commit()
    return payload


# ---------------------------------------------------------------------------
# Phase 8: Biochar Quality Assessment (Empirical Screening vs Manual Lab Entry)
# ---------------------------------------------------------------------------
class QualityEstimateRequest(BaseModel):
    feedstock_type: str = Field("wheat_straw")
    temperature_c: float = Field(500.0, ge=300, le=800)


class QualityLabCreateRequest(BaseModel):
    feedstock_type: str = Field("wheat_straw")
    temperature_c: float = Field(500.0, ge=250, le=900)
    ph: Optional[float] = Field(None, ge=3.0, le=12.5)
    ec_ds_m: Optional[float] = Field(None, ge=0.0, le=30.0)
    ash_pct: Optional[float] = Field(None, ge=0.0, le=60.0)
    fixed_carbon_pct: Optional[float] = Field(None, ge=0.0, le=95.0)
    total_carbon_pct: Optional[float] = Field(None, ge=0.0, le=98.0)
    nitrogen_pct: Optional[float] = Field(None, ge=0.0, le=10.0)
    phosphorus_pct: Optional[float] = Field(None, ge=0.0, le=10.0)
    potassium_pct: Optional[float] = Field(None, ge=0.0, le=15.0)
    surface_area_m2_g: Optional[float] = Field(None, ge=0.0, le=1200.0)
    notes: Optional[str] = Field(None, max_length=500)


@router.post("/quality/estimate", summary="Phase 8: Literature-range biochar quality screening")
def estimate_biochar_quality(req: QualityEstimateRequest):
    fs_key = _normalize_feedstock(req.feedstock_type)
    p = FEEDSTOCK_PROFILES[fs_key]
    t_norm = (req.temperature_c - 300.0) / 500.0  # [0, 1] across 300–800 C

    ph = 6.9 + t_norm * 2.9 + (p["ash"] * 0.04)
    ec = 0.8 + t_norm * 1.4 + (p["ash"] * 0.10)
    ash = p["ash"] * (1.4 + t_norm * 1.1)
    total_c = float(np.clip(52.0 + t_norm * 24.0 - p["ash"] * 0.65, 35.0, 86.0))
    fixed_c = float(np.clip(total_c * (0.72 + t_norm * 0.16), 25.0, 80.0))
    n_pct = float(np.clip(1.1 - t_norm * 0.45, 0.2, 2.0))
    p_pct = float(np.clip(0.18 + t_norm * 0.18, 0.05, 1.0))
    k_pct = float(np.clip(0.9 + (p["ash"] * 0.08), 0.3, 4.5))
    ssa = float(np.clip(18.0 + (t_norm ** 1.6) * 280.0, 10.0, 400.0))

    return {
        "feedstock_type": fs_key,
        "temperature_c": req.temperature_c,
        "source_type": "mathematical_estimate",
        "model_version": "literature-screening-v1 (no lab quality dataset)",
        "properties": {
            "ph": round(ph, 2),
            "ec_ds_m": round(ec, 2),
            "ash_pct": round(ash, 1),
            "fixed_carbon_pct": round(fixed_c, 1),
            "total_carbon_pct": round(total_c, 1),
            "nitrogen_pct": round(n_pct, 2),
            "phosphorus_pct": round(p_pct, 2),
            "potassium_pct": round(k_pct, 2),
            "surface_area_m2_g": round(ssa, 1),
        },
        "disclaimer": (
            "Screening estimates derived from general pyrolysis-temperature trends, not laboratory certification. "
            "Record actual lab measurements separately below."
        ),
    }


@router.post("/quality/lab", summary="Save user-supplied laboratory biochar quality values")
def save_lab_quality(
    req: QualityLabCreateRequest,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    rec = QualityAssessment(
        user_id=user["id"] if user else None,
        feedstock_type=_normalize_feedstock(req.feedstock_type),
        temperature_c=req.temperature_c,
        source_type="laboratory_measured",
        ph=req.ph,
        ec_ds_m=req.ec_ds_m,
        ash_pct=req.ash_pct,
        fixed_carbon_pct=req.fixed_carbon_pct,
        total_carbon_pct=req.total_carbon_pct,
        nitrogen_pct=req.nitrogen_pct,
        phosphorus_pct=req.phosphorus_pct,
        potassium_pct=req.potassium_pct,
        surface_area_m2_g=req.surface_area_m2_g,
        notes=req.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "source_type": rec.source_type, "created_at": rec.created_at.isoformat()}


@router.get("/quality", summary="List recorded biochar quality assessments")
def list_quality(db: Session = Depends(get_db), user: Optional[dict] = Depends(get_current_user)):
    init_db()
    q = db.query(QualityAssessment)
    if user:
        if user.get("role") != "admin":
            q = q.filter(QualityAssessment.user_id == user["id"])
    else:
        q = q.filter(QualityAssessment.user_id.is_(None))
    rows = q.order_by(QualityAssessment.id.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "feedstock_type": r.feedstock_type,
            "temperature_c": r.temperature_c,
            "source_type": r.source_type,
            "ph": r.ph,
            "ec_ds_m": r.ec_ds_m,
            "ash_pct": r.ash_pct,
            "fixed_carbon_pct": r.fixed_carbon_pct,
            "total_carbon_pct": r.total_carbon_pct,
            "nitrogen_pct": r.nitrogen_pct,
            "phosphorus_pct": r.phosphorus_pct,
            "potassium_pct": r.potassium_pct,
            "surface_area_m2_g": r.surface_area_m2_g,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
