"""
fields.py - Phase 11: User-entered geospatial field registry & regional biomass aggregation.
Does NOT fabricate satellite crop identification claims; operates on user coordinates & saved estimates.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db, init_db
from app.db.models import FieldRecord
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Geospatial Fields"])

RPR_TONNES_PER_HA = {
    "wheat": 4.4,
    "rice": 5.7,
    "maize": 2.8,
    "sugarcane": 21.0,
    "rice_husk": 0.94,
    "unknown": 3.0,
}


class FieldCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    crop_type: str = Field("wheat")
    area_ha: float = Field(..., gt=0, le=50000)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    boundary_geojson: Optional[str] = Field(None)
    soil_type: Optional[str] = Field(None)
    soil_ph: Optional[float] = Field(None, ge=3.0, le=11.0)
    notes: Optional[str] = Field(None, max_length=500)


@router.get("/fields", summary="List registered fields")
def list_fields(db: Session = Depends(get_db), user: Optional[dict] = Depends(get_current_user)):
    init_db()
    q = db.query(FieldRecord)
    if user:
        if user.get("role") != "admin":
            q = q.filter(FieldRecord.user_id == user["id"])
    else:
        q = q.filter(FieldRecord.user_id.is_(None))
    rows = q.order_by(FieldRecord.id.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "crop_type": r.crop_type,
            "area_ha": r.area_ha,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "boundary_geojson": r.boundary_geojson,
            "soil_type": r.soil_type,
            "soil_ph": r.soil_ph,
            "estimated_biomass_t": r.estimated_biomass_t,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/fields", summary="Register a field location and estimate biomass availability")
def create_field(
    req: FieldCreateRequest,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    crop_key = req.crop_type.lower() if req.crop_type.lower() in RPR_TONNES_PER_HA else "unknown"
    est_t = round(req.area_ha * RPR_TONNES_PER_HA[crop_key], 2)
    rec = FieldRecord(
        user_id=user["id"] if user else None,
        name=req.name.strip(),
        crop_type=crop_key,
        area_ha=req.area_ha,
        latitude=req.latitude,
        longitude=req.longitude,
        boundary_geojson=req.boundary_geojson,
        soil_type=req.soil_type,
        soil_ph=req.soil_ph,
        estimated_biomass_t=est_t,
        notes=req.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "name": rec.name,
        "crop_type": rec.crop_type,
        "area_ha": rec.area_ha,
        "latitude": rec.latitude,
        "longitude": rec.longitude,
        "estimated_biomass_t": rec.estimated_biomass_t,
        "created_at": rec.created_at.isoformat(),
    }


@router.delete("/fields/{field_id}", summary="Delete a registered field")
def delete_field(
    field_id: int,
    db: Session = Depends(get_db),
    user: Optional[dict] = Depends(get_current_user),
):
    init_db()
    rec = db.query(FieldRecord).filter(FieldRecord.id == field_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Field not found")
    if rec.user_id is not None and (not user or (user["id"] != rec.user_id and user.get("role") != "admin")):
        raise HTTPException(status_code=403, detail="Not authorized to delete this field")
    db.delete(rec)
    db.commit()
    return {"status": "deleted", "id": field_id}


@router.get("/fields/regional-summary", summary="Aggregated biomass by crop across registered fields")
def regional_summary(db: Session = Depends(get_db)):
    init_db()
    rows = db.query(FieldRecord).all()
    by_crop: dict[str, dict[str, float]] = defaultdict(lambda: {"fields": 0, "area_ha": 0.0, "biomass_t": 0.0})
    for r in rows:
        entry = by_crop[r.crop_type]
        entry["fields"] += 1
        entry["area_ha"] += r.area_ha
        entry["biomass_t"] += r.estimated_biomass_t
    return {
        "total_fields": len(rows),
        "total_area_ha": round(sum(r.area_ha for r in rows), 2),
        "total_estimated_biomass_t": round(sum(r.estimated_biomass_t for r in rows), 2),
        "by_crop": {k: {"fields": int(v["fields"]), "area_ha": round(v["area_ha"], 2), "biomass_t": round(v["biomass_t"], 2)} for k, v in by_crop.items()},
        "note": "Aggregated strictly from user-registered field entries; no satellite yield claim implied.",
    }
