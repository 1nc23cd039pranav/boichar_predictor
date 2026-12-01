"""
admin.py - RBAC-protected Admin Console APIs:
  - Dedicated Admin Login (/api/admin/login)
  - Full Registered Farmers Management (list, filter, create, edit, activate/deactivate, delete, CSV export)
  - Platform Telemetry Overview & Live ML Evaluation Metrics
"""
from __future__ import annotations

import csv
import io
import json
import sqlite3
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import (
    CHECKPOINT_DIR,
    DATABASE_PATH,
    REGRESSION_MODEL_VERSION,
    SEG_MODEL_VERSION,
    SPECTRAL_MODEL_VERSION,
)
from app.db.database import get_db, init_db
from app.db.models import (
    AuditLogEntry,
    FieldRecord,
    OptimizationRun,
    PyrolysisSimulation,
    QualityAssessment,
    User,
)
from app.routers.auth import (
    _hash_password,
    _public_user,
    _user_to_dict,
    _verify_password,
    create_access_token,
    ensure_admin_seed,
    get_current_user,
    get_user_by_email,
    require_current_user,
)

router = APIRouter(prefix="/api", tags=["Admin & Research"])


class AdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class AdminFarmerCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    organization: Optional[str] = Field(None, max_length=180)
    region: Optional[str] = Field(None, max_length=120)
    preferred_crop: Optional[str] = Field(None, max_length=64)


class AdminFarmerUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    email: Optional[str] = Field(None, min_length=3, max_length=255)
    organization: Optional[str] = Field(None, max_length=180)
    region: Optional[str] = Field(None, max_length=120)
    preferred_crop: Optional[str] = Field(None, max_length=64)
    is_active: Optional[bool] = None
    new_password: Optional[str] = Field(None, min_length=6, max_length=128)


def require_admin(user: dict = Depends(require_current_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Administrator role required.")
    return user


def _read_json(path: Path) -> Optional[dict]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _log_admin_action(db: Session, admin_id: Optional[int], action: str, target_id: Optional[int], detail: str) -> None:
    db.add(
        AuditLogEntry(
            user_id=admin_id,
            action=action,
            resource_type="user",
            resource_id=target_id,
            detail=detail,
        )
    )


def _enrich_users(db: Session, users: list[User]) -> list[dict]:
    user_ids = [u.id for u in users]
    field_stats: dict[int, tuple[int, float, float]] = {}
    sim_counts: dict[int, int] = {}
    opt_counts: dict[int, int] = {}
    qual_counts: dict[int, int] = {}

    if user_ids:
        for uid, cnt, area_sum, bio_sum in (
            db.query(
                FieldRecord.user_id,
                func.count(FieldRecord.id),
                func.coalesce(func.sum(FieldRecord.area_ha), 0.0),
                func.coalesce(func.sum(FieldRecord.estimated_biomass_t), 0.0),
            )
            .filter(FieldRecord.user_id.in_(user_ids))
            .group_by(FieldRecord.user_id)
            .all()
        ):
            if uid is not None:
                field_stats[int(uid)] = (int(cnt), float(area_sum or 0.0), float(bio_sum or 0.0))

        for uid, cnt in (
            db.query(PyrolysisSimulation.user_id, func.count(PyrolysisSimulation.id))
            .filter(PyrolysisSimulation.user_id.in_(user_ids))
            .group_by(PyrolysisSimulation.user_id)
            .all()
        ):
            if uid is not None:
                sim_counts[int(uid)] = int(cnt)

        for uid, cnt in (
            db.query(OptimizationRun.user_id, func.count(OptimizationRun.id))
            .filter(OptimizationRun.user_id.in_(user_ids))
            .group_by(OptimizationRun.user_id)
            .all()
        ):
            if uid is not None:
                opt_counts[int(uid)] = int(cnt)

        for uid, cnt in (
            db.query(QualityAssessment.user_id, func.count(QualityAssessment.id))
            .filter(QualityAssessment.user_id.in_(user_ids))
            .group_by(QualityAssessment.user_id)
            .all()
        ):
            if uid is not None:
                qual_counts[int(uid)] = int(cnt)

    enriched: list[dict] = []
    for u in users:
        pub = _public_user(_user_to_dict(u))
        f_cnt, area_sum, bio_sum = field_stats.get(u.id, (0, 0.0, 0.0))
        pub["fields_count"] = f_cnt
        pub["total_area_ha"] = round(area_sum, 2)
        pub["total_biomass_t"] = round(bio_sum, 2)
        pub["simulations_count"] = sim_counts.get(u.id, 0)
        pub["optimizations_count"] = opt_counts.get(u.id, 0)
        pub["quality_count"] = qual_counts.get(u.id, 0)
        enriched.append(pub)
    return enriched


@router.post("/admin/login", summary="Administrator Panel Sign-In")
async def admin_login(body: AdminLoginRequest, db: Session = Depends(get_db)):
    ensure_admin_seed()
    user = get_user_by_email(body.email)
    if not user or not _verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid administrator email or password.")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="This account is deactivated.")
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator privileges required. Regular farmer accounts cannot access the Admin Panel.",
        )

    _log_admin_action(db, user["id"], "admin_login", user["id"], f"Admin signed in: {user['email']}")
    db.commit()
    token = create_access_token({"sub": user["email"], "role": user["role"], "uid": user["id"]})
    return {"access_token": token, "token_type": "bearer", "user": _public_user(user)}


@router.get("/admin/farmers", summary="List and filter registered farmers for Admin management")
def list_farmers(
    search: Optional[str] = Query(default=None, max_length=120),
    status: Literal["all", "active", "inactive"] = Query(default="all"),
    region: Optional[str] = Query(default=None, max_length=120),
    role: Literal["farmer", "all"] = Query(default="farmer"),
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    q = db.query(User)
    if role == "farmer":
        q = q.filter(User.role == "farmer")
    if status == "active":
        q = q.filter(User.is_active.is_(True))
    elif status == "inactive":
        q = q.filter(User.is_active.is_(False))
    if region and region.strip():
        q = q.filter(func.lower(User.region) == region.strip().lower())

    all_matching = q.order_by(User.id.desc()).all()
    if search and search.strip():
        needle = search.strip().lower()
        all_matching = [
            u
            for u in all_matching
            if needle in (u.name or "").lower()
            or needle in (u.email or "").lower()
            or needle in (u.organization or "").lower()
            or needle in (u.region or "").lower()
            or needle in (u.preferred_crop or "").lower()
        ]

    farmer_base_q = db.query(User).filter(User.role == "farmer")
    total_farmers = farmer_base_q.count()
    active_farmers = farmer_base_q.filter(User.is_active.is_(True)).count()
    inactive_farmers = farmer_base_q.filter(User.is_active.is_(False)).count()
    distinct_regions = sorted(
        {
            r[0].strip()
            for r in farmer_base_q.with_entities(User.region).all()
            if r[0] and r[0].strip()
        }
    )

    return {
        "admin": {"id": admin_user["id"], "email": admin_user["email"]},
        "summary": {
            "total_farmers": total_farmers,
            "active_farmers": active_farmers,
            "inactive_farmers": inactive_farmers,
            "matching_count": len(all_matching),
            "regions": distinct_regions,
        },
        "farmers": _enrich_users(db, all_matching),
    }


@router.get("/admin/farmers/{farmer_id}", summary="Get complete farmer profile, fields, and activity details")
def get_farmer_detail(
    farmer_id: int,
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    u = db.query(User).filter(User.id == farmer_id, User.role == "farmer").first()
    if not u:
        raise HTTPException(status_code=404, detail="Registered farmer not found.")
    profile = _enrich_users(db, [u])[0]
    fields = (
        db.query(FieldRecord)
        .filter(FieldRecord.user_id == farmer_id)
        .order_by(FieldRecord.id.desc())
        .all()
    )
    sims = (
        db.query(PyrolysisSimulation)
        .filter(PyrolysisSimulation.user_id == farmer_id)
        .order_by(PyrolysisSimulation.id.desc())
        .limit(20)
        .all()
    )
    opts = (
        db.query(OptimizationRun)
        .filter(OptimizationRun.user_id == farmer_id)
        .order_by(OptimizationRun.id.desc())
        .limit(20)
        .all()
    )
    quals = (
        db.query(QualityAssessment)
        .filter(QualityAssessment.user_id == farmer_id)
        .order_by(QualityAssessment.id.desc())
        .limit(20)
        .all()
    )
    return {
        "farmer": profile,
        "fields": [
            {
                "id": f.id,
                "name": f.name,
                "crop_type": f.crop_type,
                "area_ha": f.area_ha,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "soil_type": f.soil_type,
                "estimated_biomass_t": f.estimated_biomass_t,
                "created_at": f.created_at.isoformat(),
            }
            for f in fields
        ],
        "simulations": [
            {
                "id": s.id,
                "name": s.name,
                "feedstock_type": s.feedstock_type,
                "temperature_c": s.temperature_c,
                "predicted_biochar_kg": s.predicted_biochar_kg,
                "created_at": s.created_at.isoformat(),
            }
            for s in sims
        ],
        "optimizations_count": len(opts),
        "quality_count": len(quals),
    }


@router.post("/admin/farmers", summary="Create a farmer account from the Admin Panel")
def create_farmer_by_admin(
    body: AdminFarmerCreateRequest,
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    clean_email = body.email.strip().lower()
    if db.query(User).filter(User.email == clean_email).first():
        raise HTTPException(status_code=400, detail="Email already registered.")

    from datetime import datetime, timezone

    u = User(
        email=clean_email,
        password_hash=_hash_password(body.password),
        name=body.name.strip(),
        role="farmer",
        organization=(body.organization or "").strip() or None,
        region=(body.region or "").strip() or None,
        preferred_crop=(body.preferred_crop or "").strip() or None,
        is_active=True,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(u)
    db.flush()
    _log_admin_action(db, admin_user["id"], "admin_create_farmer", u.id, f"Created farmer {clean_email}")
    db.commit()
    db.refresh(u)
    return {"status": "created", "farmer": _enrich_users(db, [u])[0]}


@router.patch("/admin/farmers/{farmer_id}", summary="Update farmer details, status, or reset password")
def update_farmer_by_admin(
    farmer_id: int,
    body: AdminFarmerUpdateRequest,
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    u = db.query(User).filter(User.id == farmer_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="Farmer account not found.")

    if body.is_active is False and u.id == admin_user["id"]:
        raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own active session.")

    if body.email is not None:
        clean_email = body.email.strip().lower()
        conflict = db.query(User).filter(User.email == clean_email, User.id != farmer_id).first()
        if conflict:
            raise HTTPException(status_code=400, detail="Another account already uses that email address.")
        u.email = clean_email

    if body.name is not None:
        u.name = body.name.strip()
    if body.organization is not None:
        u.organization = body.organization.strip() or None
    if body.region is not None:
        u.region = body.region.strip() or None
    if body.preferred_crop is not None:
        u.preferred_crop = body.preferred_crop.strip() or None
    if body.is_active is not None:
        u.is_active = bool(body.is_active)
    if body.new_password is not None and body.new_password.strip():
        u.password_hash = _hash_password(body.new_password.strip())

    _log_admin_action(
        db,
        admin_user["id"],
        "admin_update_farmer",
        u.id,
        f"Updated farmer #{u.id} ({u.email}) active={u.is_active}",
    )
    db.commit()
    db.refresh(u)
    return {"status": "updated", "farmer": _enrich_users(db, [u])[0]}


@router.delete("/admin/farmers/{farmer_id}", summary="Delete a registered farmer account cleanly")
def delete_farmer_by_admin(
    farmer_id: int,
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    u = db.query(User).filter(User.id == farmer_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="Farmer account not found.")
    if u.id == admin_user["id"] or u.role == "admin":
        raise HTTPException(status_code=403, detail="Administrator accounts cannot be deleted here.")

    target_email = u.email
    for model_cls in (FieldRecord, PyrolysisSimulation, OptimizationRun, QualityAssessment, AuditLogEntry):
        db.query(model_cls).filter(model_cls.user_id == farmer_id).update(
            {model_cls.user_id: None}, synchronize_session=False
        )
    db.delete(u)
    _log_admin_action(db, admin_user["id"], "admin_delete_farmer", farmer_id, f"Deleted farmer {target_email}")
    db.commit()
    return {"status": "deleted", "id": farmer_id, "email": target_email}


@router.get("/admin/farmers/csv", summary="Export registered farmers CSV for administrators")
def export_farmers_csv(
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    farmers = db.query(User).filter(User.role == "farmer").order_by(User.id.desc()).all()
    enriched = _enrich_users(db, farmers)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "name", "email", "role", "organization", "region", "preferred_crop",
        "is_active", "fields_count", "total_area_ha", "total_biomass_t", "created_at",
    ])
    for f in enriched:
        writer.writerow([
            f["id"], f["name"], f["email"], f["role"],
            f.get("organization") or "", f.get("region") or "", f.get("preferred_crop") or "",
            f["is_active"], f["fields_count"], f["total_area_ha"], f["total_biomass_t"],
            f["created_at"],
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="registered_farmers.csv"'},
    )


@router.get("/admin/overview", summary="RBAC Admin telemetry overview")
def admin_overview(
    admin_user: dict = Depends(require_admin),
    db: Session = Depends(get_db),
):
    init_db()
    users = db.query(User).order_by(User.id.desc()).limit(100).all()
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        analysis_count = conn.execute("SELECT COUNT(*) FROM analysis_logs").fetchone()[0]
        recent_logs = [dict(r) for r in conn.execute("SELECT * FROM analysis_logs ORDER BY id DESC LIMIT 15").fetchall()]
    except Exception:
        analysis_count = 0
        recent_logs = []
    finally:
        conn.close()

    audits = db.query(AuditLogEntry).order_by(AuditLogEntry.id.desc()).limit(30).all()
    farmer_q = db.query(User).filter(User.role == "farmer")
    return {
        "admin": {"id": admin_user["id"], "email": admin_user["email"]},
        "counts": {
            "users": db.query(User).count(),
            "farmers": farmer_q.count(),
            "active_farmers": farmer_q.filter(User.is_active.is_(True)).count(),
            "analyses": analysis_count,
            "fields": db.query(FieldRecord).count(),
            "simulations": db.query(PyrolysisSimulation).count(),
            "optimizations": db.query(OptimizationRun).count(),
            "quality_records": db.query(QualityAssessment).count(),
        },
        "users": _enrich_users(db, users),
        "model_versions": {
            "segmentation": SEG_MODEL_VERSION,
            "spectral": SPECTRAL_MODEL_VERSION,
            "regression": REGRESSION_MODEL_VERSION,
            "classifier_ckpt": (CHECKPOINT_DIR / "residue_classifier.pt").exists(),
            "detector_ckpt": (CHECKPOINT_DIR / "roboflow_detector" / "weights" / "best.pt").exists(),
        },
        "recent_analyses": recent_logs,
        "audit_logs": [
            {"id": a.id, "action": a.action, "resource_type": a.resource_type, "detail": a.detail, "created_at": a.created_at.isoformat()}
            for a in audits
        ],
    }


@router.get("/research/metrics", summary="Live model & dataset evaluation telemetry")
def research_metrics():
    return {
        "classifier": _read_json(CHECKPOINT_DIR / "classifier_eval.json")
        or {"status": "not_evaluated", "note": "Run ml/train_classifier.py to evaluate."},
        "detector": _read_json(CHECKPOINT_DIR / "detector_eval.json")
        or {"status": "1_epoch_baseline", "metrics": {"precision": 0.007, "recall": 0.1813, "mAP50": 0.0281, "mAP50_95": 0.0167}},
        "segmentation": _read_json(CHECKPOINT_DIR / "segmentation_eval.json")
        or {"status": "not_evaluated", "note": "Run ml/eval_cv.py to evaluate."},
        "spectral": _read_json(CHECKPOINT_DIR / "spectral_eval.json")
        or {"status": "not_evaluated", "note": "Run ml/eval_spectral.py to evaluate."},
        "biochar_regression": _read_json(CHECKPOINT_DIR / "biochar_yield_eval.json")
        or {"status": "awaiting_experimental_dataset", "note": "Experimental lab CSV required."},
    }


@router.get("/reports/csv", summary="Phase 14: Export analysis logs as CSV")
def export_analyses_csv():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT * FROM analysis_logs ORDER BY id DESC LIMIT 500").fetchall()
    except Exception:
        rows = []
    finally:
        conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "created_at", "crop", "area_m2", "stubble_height_m",
        "moisture_content", "lcr", "scr", "dry_mass_kg",
        "biochar_yield_kg", "n_offset_pct", "p_offset_pct", "high_cn_flag", "mode",
    ])
    for r in rows:
        writer.writerow([
            r["id"], r["created_at"], r["crop"], r["area_m2"], r["stubble_height_m"],
            r["moisture_content"], r["lcr"], r["scr"], r["dry_mass_kg"],
            r["biochar_yield_kg"], r["n_offset_pct"], r["p_offset_pct"], r["high_cn_flag"], r["mode"],
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="agribiochar_analyses.csv"'},
    )


@router.delete("/analyses/{analysis_id}", summary="Delete an analysis record")
def delete_analysis_log(analysis_id: int, user: Optional[dict] = Depends(get_current_user)):
    conn = sqlite3.connect(DATABASE_PATH)
    try:
        cur = conn.execute("DELETE FROM analysis_logs WHERE id = ?", (analysis_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Analysis log not found")
    finally:
        conn.close()
    return {"status": "deleted", "id": analysis_id, "requested_by": user["email"] if user else "anonymous"}
