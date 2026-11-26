"""
dashboard.py - Database-driven dashboard metrics & paginated analysis logs.
Preserves legacy GET /api/analyses (handled by main.py returning list[AnalysisLog])
and exposes paginated queries at GET /api/analyses/paginated.
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.config import DATABASE_PATH
from app.services.analysis_log import initialize_database

router = APIRouter(prefix="/api", tags=["Dashboard"])


def _get_conn() -> sqlite3.Connection:
    initialize_database()
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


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
def get_dashboard_stats():
    conn = _get_conn()
    try:
        total = conn.execute("SELECT COUNT(*) FROM analysis_logs").fetchone()[0]
        totals = conn.execute("""
            SELECT
                COALESCE(SUM(dry_mass_kg), 0) as total_biomass,
                COALESCE(SUM(biochar_yield_kg), 0) as total_biochar,
                COALESCE(AVG(scr), 0) as avg_scr
            FROM analysis_logs
        """).fetchone()

        crop_rows = conn.execute("SELECT crop, COUNT(*) as cnt FROM analysis_logs GROUP BY crop").fetchall()
        crop_dist = {row["crop"]: row["cnt"] for row in crop_rows}

        mode_rows = conn.execute("SELECT mode, COUNT(*) as cnt FROM analysis_logs GROUP BY mode").fetchall()
        mode_dist = {row["mode"]: row["cnt"] for row in mode_rows}

        week = conn.execute(
            "SELECT COUNT(*) FROM analysis_logs WHERE created_at >= datetime('now', '-7 days')"
        ).fetchone()[0]
        month = conn.execute(
            "SELECT COUNT(*) FROM analysis_logs WHERE created_at >= datetime('now', '-30 days')"
        ).fetchone()[0]

        recent_rows = conn.execute("""
            SELECT id, created_at, crop, area_m2, dry_mass_kg, biochar_yield_kg, scr, mode
            FROM analysis_logs ORDER BY id DESC LIMIT 10
        """).fetchall()
        recent = [dict(r) for r in recent_rows]

        conf_rows = conn.execute("SELECT mode FROM analysis_logs").fetchall()
        avg_conf = (
            sum(0.75 if r["mode"] == "full" else 0.4 for r in conf_rows) / len(conf_rows)
            if conf_rows else 0.0
        )

        # Approximate indicative CO2e conversion from stable C screening assumptions
        carbon_saved = totals["total_biochar"] * 0.70 * 0.80 * (44.0 / 12.0) if totals["total_biochar"] else 0.0

        return DashboardStats(
            total_analyses=total,
            total_biomass_kg=round(totals["total_biomass"], 2),
            total_biochar_kg=round(totals["total_biochar"], 2),
            avg_confidence_score=round(avg_conf, 2),
            avg_scr=round(totals["avg_scr"], 3),
            crop_distribution=crop_dist,
            mode_distribution=mode_dist,
            total_carbon_saved_kg=round(carbon_saved, 2),
            recent_analyses=recent,
            analyses_this_week=week,
            analyses_this_month=month,
        )
    finally:
        conn.close()


@router.get("/analyses/paginated", summary="Paginated analysis history with crop filtering")
def list_analyses_paginated(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    crop: Optional[str] = None,
):
    conn = _get_conn()
    try:
        offset = (page - 1) * per_page
        where = "WHERE crop = ?" if crop else ""
        params_count = (crop,) if crop else ()
        params_data = (crop, per_page, offset) if crop else (per_page, offset)

        total = conn.execute(f"SELECT COUNT(*) FROM analysis_logs {where}", params_count).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM analysis_logs {where} ORDER BY id DESC LIMIT ? OFFSET ?",
            params_data,
        ).fetchall()

        return {
            "analyses": [dict(r) for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": max(1, (total + per_page - 1) // per_page),
        }
    finally:
        conn.close()
