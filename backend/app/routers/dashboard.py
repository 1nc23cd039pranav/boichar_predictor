"""
dashboard.py - Strictly per-farmer database-driven dashboard & unified activity history.
Scopes every logged-in farmer strictly to their own `user_id` records across ALL platform
modules (Photo Analyses, Fields, Biomass, Carbon, Simulations, Optimizations, Quality, AI Chat)
without leaking anonymous or other farmers' records.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.database import get_db, init_db
from app.db.models import (
    AnalysisRecord,
    BiomassRecord,
    CarbonAssessment,
    FieldRecord,
    OptimizationRun,
    PyrolysisSimulation,
    QualityAssessment,
)
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Dashboard"])


class DashboardStats(BaseModel):
    is_authenticated: bool = False
    total_analyses: int = 0
    total_biomass_kg: float = 0.0
    total_biochar_kg: float = 0.0
    avg_confidence_score: float = 0.0
    avg_scr: float = 0.0
    crop_distribution: dict = {}
    mode_distribution: dict = {}
    module_distribution: dict = {}
    total_carbon_saved_kg: float = 0.0
    recent_analyses: list = []
    analyses_this_week: int = 0
    analyses_this_month: int = 0
    activity_counts: dict = {}
    recent_activities: list = []


def _scope_query(query, model, user: Optional[dict]):
    if user and user.get("role") == "admin":
        return query
    if user:
        return query.filter(model.user_id == user["id"])
    return query.filter(model.user_id.is_(None))


def _iso_dt(val) -> str:
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val or "")


def _collect_unified_activities(db: Session, user: Optional[dict]) -> tuple[dict[str, int], list[dict]]:
    """Gather all farmer activities across every platform module cleanly sorted newest-first."""
    analyses = _scope_query(db.query(AnalysisRecord), AnalysisRecord, user).order_by(AnalysisRecord.id.desc()).limit(100).all()
    fields = _scope_query(db.query(FieldRecord), FieldRecord, user).order_by(FieldRecord.id.desc()).limit(100).all()
    biomass = _scope_query(db.query(BiomassRecord), BiomassRecord, user).order_by(BiomassRecord.id.desc()).limit(100).all()
    carbon = _scope_query(db.query(CarbonAssessment), CarbonAssessment, user).order_by(CarbonAssessment.id.desc()).limit(100).all()
    sims = _scope_query(db.query(PyrolysisSimulation), PyrolysisSimulation, user).order_by(PyrolysisSimulation.id.desc()).limit(100).all()
    opts = _scope_query(db.query(OptimizationRun), OptimizationRun, user).order_by(OptimizationRun.id.desc()).limit(100).all()
    quals = _scope_query(db.query(QualityAssessment), QualityAssessment, user).order_by(QualityAssessment.id.desc()).limit(100).all()

    counts = {
        "analyses": _scope_query(db.query(AnalysisRecord), AnalysisRecord, user).count(),
        "fields": _scope_query(db.query(FieldRecord), FieldRecord, user).count(),
        "biomass": _scope_query(db.query(BiomassRecord), BiomassRecord, user).count(),
        "carbon": _scope_query(db.query(CarbonAssessment), CarbonAssessment, user).count(),
        "simulations": _scope_query(db.query(PyrolysisSimulation), PyrolysisSimulation, user).count(),
        "optimizations": _scope_query(db.query(OptimizationRun), OptimizationRun, user).count(),
        "quality": _scope_query(db.query(QualityAssessment), QualityAssessment, user).count(),
    }
    counts["total"] = sum(counts.values())

    items: list[dict] = []
    for r in analyses:
        crop_lbl = r.detected_crop_variety or r.crop.replace("_", " ").title()
        items.append({
            "uid": f"analysis-{r.id}",
            "id": r.id,
            "module": "analysis",
            "module_label": "Field Analysis",
            "title": f"{crop_lbl} Photo Analysis",
            "summary": f"{r.area_m2:.1f} m² · SCR {r.scr * 100:.1f}% · Dry mass {r.dry_mass_kg:.1f} kg",
            "metric": f"{r.biochar_yield_kg:.2f} kg biochar",
            "crop": r.crop,
            "created_at": _iso_dt(r.created_at),
            "route": "/analyze",
        })

    for f in fields:
        items.append({
            "uid": f"field-{f.id}",
            "id": f.id,
            "module": "field",
            "module_label": "Field Registry",
            "title": f"Registered Field: {f.name}",
            "summary": f"{f.crop_type.replace('_', ' ').title()} · {f.area_ha:.2f} ha · ({f.latitude:.4f}, {f.longitude:.4f})",
            "metric": f"{f.estimated_biomass_t:.2f} t est. biomass",
            "crop": f.crop_type,
            "created_at": _iso_dt(f.created_at),
            "route": "/map",
        })

    for b in biomass:
        items.append({
            "uid": f"biomass-{b.id}",
            "id": b.id,
            "module": "biomass",
            "module_label": "Biomass Estimate",
            "title": f"Biomass Screening: {b.crop_type.replace('_', ' ').title()}",
            "summary": f"{b.field_area_ha:.2f} ha · Fresh {b.fresh_biomass_t:.2f} t · Dry {b.dry_biomass_t:.2f} t",
            "metric": f"{b.collectable_dry_t:.2f} t collectable",
            "crop": b.crop_type,
            "created_at": _iso_dt(b.created_at),
            "route": "/biomass",
        })

    for c in carbon:
        items.append({
            "uid": f"carbon-{c.id}",
            "id": c.id,
            "module": "carbon",
            "module_label": "Carbon Calculator",
            "title": f"Carbon Screening: {c.crop_type.replace('_', ' ').title()}",
            "summary": f"{c.dry_biomass_kg:.0f} kg dry biomass · Stored {c.stored_co2e_kg:.1f} kg CO2e",
            "metric": f"{c.net_avoided_co2e_kg:.1f} kg net avoided CO2e",
            "crop": c.crop_type,
            "created_at": _iso_dt(c.created_at),
            "route": "/carbon",
        })

    for s in sims:
        items.append({
            "uid": f"simulation-{s.id}",
            "id": s.id,
            "module": "simulation",
            "module_label": "Pyrolysis Simulator",
            "title": s.name,
            "summary": f"{s.feedstock_type.replace('_', ' ')} · {s.temperature_c:.0f} °C ({s.kiln_type})",
            "metric": f"{s.predicted_biochar_kg:.1f} kg ({s.predicted_yield_pct:.1f}%)",
            "crop": s.feedstock_type,
            "created_at": _iso_dt(s.created_at),
            "route": "/simulator",
        })

    for o in opts:
        items.append({
            "uid": f"optimization-{o.id}",
            "id": o.id,
            "module": "optimization",
            "module_label": "Process Optimizer",
            "title": f"Optimization ({o.objective.replace('_', ' ')})",
            "summary": f"{o.feedstock_type.replace('_', ' ')} · Optimal {o.best_temp_c:.0f} °C / {o.best_residence_min:.0f} min",
            "metric": f"{o.expected_yield_pct:.1f}% yield",
            "crop": o.feedstock_type,
            "created_at": _iso_dt(o.created_at),
            "route": "/optimizer",
        })

    for q_row in quals:
        ph_part = f" · pH {q_row.ph}" if q_row.ph is not None else ""
        items.append({
            "uid": f"quality-{q_row.id}",
            "id": q_row.id,
            "module": "quality",
            "module_label": "Biochar Quality",
            "title": f"Quality Record ({q_row.source_type.replace('_', ' ')})",
            "summary": f"{q_row.feedstock_type.replace('_', ' ')} at {q_row.temperature_c:.0f} °C{ph_part}",
            "metric": f"{q_row.fixed_carbon_pct:.1f}% FC" if q_row.fixed_carbon_pct is not None else "Recorded",
            "crop": q_row.feedstock_type,
            "created_at": _iso_dt(q_row.created_at),
            "route": "/quality",
        })

    items.sort(key=lambda item: item["created_at"], reverse=True)
    return counts, items


@router.get("/dashboard-stats", response_model=DashboardStats, summary="Aggregated dashboard statistics scoped strictly to the user")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    rows = _scope_query(db.query(AnalysisRecord), AnalysisRecord, user).order_by(AnalysisRecord.id.desc()).all()
    total = len(rows)
    total_biomass = sum(r.dry_mass_kg for r in rows)
    total_biochar = sum(r.biochar_yield_kg for r in rows)
    avg_scr = (sum(r.scr for r in rows) / total) if total else 0.0

    crop_dist: dict[str, int] = {}
    mode_dist: dict[str, int] = {}
    now = datetime.now(timezone.utc)
    week_ago = (now - timedelta(days=7)).isoformat()
    month_ago = (now - timedelta(days=30)).isoformat()
    week = 0
    month = 0
    conf_sum = 0.0

    for r in rows:
        crop_dist[r.crop] = crop_dist.get(r.crop, 0) + 1
        mode_dist[r.mode] = mode_dist.get(r.mode, 0) + 1
        if r.created_at >= week_ago:
            week += 1
        if r.created_at >= month_ago:
            month += 1
        conf_sum += 0.75 if r.mode == "full" else 0.4

    recent = [
        {
            "id": r.id,
            "user_id": r.user_id,
            "created_at": r.created_at,
            "crop": r.crop,
            "detected_crop_variety": r.detected_crop_variety,
            "area_m2": r.area_m2,
            "dry_mass_kg": r.dry_mass_kg,
            "biochar_yield_kg": r.biochar_yield_kg,
            "scr": r.scr,
            "mode": r.mode,
        }
        for r in rows[:10]
    ]
    avg_conf = (conf_sum / total) if total else 0.0
    carbon_saved = total_biochar * 0.70 * 0.80 * (44.0 / 12.0) if total_biochar else 0.0

    activity_counts, all_activities = _collect_unified_activities(db, user)
    module_dist = {
        k: v
        for k, v in activity_counts.items()
        if k != "total" and v > 0
    }

    return DashboardStats(
        is_authenticated=user is not None,
        total_analyses=total,
        total_biomass_kg=round(total_biomass, 2),
        total_biochar_kg=round(total_biochar, 2),
        avg_confidence_score=round(avg_conf, 2),
        avg_scr=round(avg_scr, 3),
        crop_distribution=crop_dist,
        mode_distribution=mode_dist,
        module_distribution=module_dist,
        total_carbon_saved_kg=round(carbon_saved, 2),
        recent_analyses=recent,
        analyses_this_week=week,
        analyses_this_month=month,
        activity_counts=activity_counts,
        recent_activities=all_activities[:15],
    )


@router.get("/my-history", summary="Unified activity history scoped strictly to the signed-in farmer")
def get_my_history(
    module: Literal["all", "analysis", "field", "biomass", "carbon", "simulation", "optimization", "quality"] = Query(default="all"),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    counts, items = _collect_unified_activities(db, user)
    if module != "all":
        items = [item for item in items if item["module"] == module]
    total = len(items)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page
    return {
        "is_authenticated": user is not None,
        "user": {"id": user["id"], "name": user["name"], "email": user["email"], "region": user.get("region")} if user else None,
        "counts": counts,
        "activities": items[start:end],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    }


@router.get("/analyses/paginated", summary="Paginated analysis history strictly scoped to the user")
def list_analyses_paginated(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    crop: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    q = _scope_query(db.query(AnalysisRecord), AnalysisRecord, user)
    if crop:
        q = q.filter(func.lower(AnalysisRecord.crop) == crop.strip().lower())

    total = q.count()
    offset = (page - 1) * per_page
    rows = q.order_by(AnalysisRecord.id.desc()).offset(offset).limit(per_page).all()
    items = [
        {
            "id": r.id,
            "user_id": r.user_id,
            "created_at": r.created_at,
            "crop": r.crop,
            "detected_crop_variety": r.detected_crop_variety,
            "area_m2": r.area_m2,
            "stubble_height_m": r.stubble_height_m,
            "moisture_content": r.moisture_content,
            "lcr": r.lcr,
            "scr": r.scr,
            "dry_mass_kg": r.dry_mass_kg,
            "biochar_yield_kg": r.biochar_yield_kg,
            "n_offset_pct": r.n_offset_pct,
            "p_offset_pct": r.p_offset_pct,
            "high_cn_flag": bool(r.high_cn_flag),
            "mode": r.mode,
        }
        for r in rows
    ]
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "analyses": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    }
