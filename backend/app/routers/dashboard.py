"""
dashboard.py - Database-driven dashboard metrics & paginated analysis logs via SQLAlchemy.
Works identically across WAL SQLite and PostgreSQL without bypassing DATABASE_URL.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.database import get_db, init_db
from app.db.models import AnalysisRecord
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Dashboard"])


class DashboardStats(BaseModel):
    total_analyses: int = 0
    total_biomass_kg: float = 0.0
    total_biochar_kg: float = 0.0
    avg_confidence_score: float = 0.0
    avg_scr: float = 0.0
    crop_distribution: dict = {}
    mode_distribution: dict = {}
    total_carbon_saved_kg: float = 0.0
    recent_analyses: list = []
    analyses_this_week: int = 0
    analyses_this_month: int = 0


@router.get("/dashboard-stats", response_model=DashboardStats, summary="Aggregated dashboard statistics")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    base_q = db.query(AnalysisRecord)
    if user and user.get("role") == "farmer":
        base_q = base_q.filter((AnalysisRecord.user_id == user["id"]) | (AnalysisRecord.user_id.is_(None)))

    rows = base_q.order_by(AnalysisRecord.id.desc()).all()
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

    return DashboardStats(
        total_analyses=total,
        total_biomass_kg=round(total_biomass, 2),
        total_biochar_kg=round(total_biochar, 2),
        avg_confidence_score=round(avg_conf, 2),
        avg_scr=round(avg_scr, 3),
        crop_distribution=crop_dist,
        mode_distribution=mode_dist,
        total_carbon_saved_kg=round(carbon_saved, 2),
        recent_analyses=recent,
        analyses_this_week=week,
        analyses_this_month=month,
    )


@router.get("/analyses/paginated", summary="Paginated analysis history with crop filtering")
def list_analyses_paginated(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    crop: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    q = db.query(AnalysisRecord)
    if user and user.get("role") == "farmer":
        q = q.filter((AnalysisRecord.user_id == user["id"]) | (AnalysisRecord.user_id.is_(None)))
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
