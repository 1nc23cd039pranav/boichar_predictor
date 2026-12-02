"""
analysis_log.py - Unified persistent analysis storage via SQLAlchemy (PostgreSQL / WAL SQLite).
Links every field analysis to the authenticated user (when signed in) and persists
full detected crop variety + advisory JSON cleanly.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from app.db.database import SessionLocal, init_db
from app.db.models import AnalysisRecord


def initialize_database() -> None:
    init_db()


def _record_to_dict(r: AnalysisRecord) -> dict[str, Any]:
    return {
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


def save_analysis(analysis: dict[str, Any], user_id: Optional[int] = None) -> int:
    init_db()
    advisory_payload = analysis.get("advisory")
    with SessionLocal() as db:
        rec = AnalysisRecord(
            user_id=user_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            crop=str(analysis["crop"]),
            detected_crop_variety=analysis.get("detected_crop_variety"),
            area_m2=float(analysis["area_m2"]),
            stubble_height_m=float(analysis["stubble_height_m"]),
            moisture_content=float(analysis["spectral"]["moisture_content"]),
            lcr=float(analysis["spectral"]["lcr"]),
            scr=float(analysis["segmentation"]["scr"]),
            dry_mass_kg=float(analysis["pyrolysis"]["dry_mass_kg"]),
            biochar_yield_kg=float(analysis["pyrolysis"]["biochar_yield"]["central"]),
            n_offset_pct=float(analysis["pyrolysis"]["n_offset_pct"]),
            p_offset_pct=float(analysis["pyrolysis"]["p_offset_pct"]),
            high_cn_flag=int(bool(analysis["pyrolysis"]["high_cn_flag"])),
            mode=str(analysis["mode"]),
            advisory_json=json.dumps(advisory_payload, ensure_ascii=False) if advisory_payload else None,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return int(rec.id)


def list_analyses(
    limit: int = 50,
    user_id: Optional[int] = None,
    anonymous_only: bool = False,
) -> list[dict[str, Any]]:
    init_db()
    bounded_limit = max(1, min(limit, 100))
    with SessionLocal() as db:
        q = db.query(AnalysisRecord)
        if user_id is not None:
            q = q.filter(AnalysisRecord.user_id == user_id)
        elif anonymous_only:
            q = q.filter(AnalysisRecord.user_id.is_(None))
        rows = q.order_by(AnalysisRecord.id.desc()).limit(bounded_limit).all()
    return [_record_to_dict(r) for r in rows]
