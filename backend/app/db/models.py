"""
models.py - Normalized relational entities for AgriBiochar Intelligence.
Compatible with SQLite and PostgreSQL.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="farmer", nullable=False)
    organization: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    preferred_crop: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[str] = mapped_column(
        String(64), default=lambda: _utcnow().isoformat(), nullable=False
    )


class FieldRecord(Base):
    __tablename__ = "fields"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    crop_type: Mapped[str] = mapped_column(String(48), nullable=False)
    area_ha: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    boundary_geojson: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    soil_type: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    soil_ph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_biomass_t: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PyrolysisSimulation(Base):
    __tablename__ = "pyrolysis_simulations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    feedstock_type: Mapped[str] = mapped_column(String(48), nullable=False)
    feedstock_kg: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    residence_time_min: Mapped[float] = mapped_column(Float, nullable=False)
    heating_rate_c_min: Mapped[float] = mapped_column(Float, nullable=False)
    moisture_pct: Mapped[float] = mapped_column(Float, nullable=False)
    kiln_type: Mapped[str] = mapped_column(String(32), nullable=False)
    predicted_yield_pct: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_biochar_kg: Mapped[float] = mapped_column(Float, nullable=False)
    scenario_tag: Mapped[str] = mapped_column(String(48), default="custom", nullable=False)
    outputs_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    objective: Mapped[str] = mapped_column(String(64), nullable=False)
    feedstock_type: Mapped[str] = mapped_column(String(48), nullable=False)
    feedstock_kg: Mapped[float] = mapped_column(Float, nullable=False)
    best_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    best_residence_min: Mapped[float] = mapped_column(Float, nullable=False)
    best_heating_rate: Mapped[float] = mapped_column(Float, nullable=False)
    expected_yield_pct: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_cost_inr: Mapped[float] = mapped_column(Float, nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class QualityAssessment(Base):
    __tablename__ = "biochar_quality_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    feedstock_type: Mapped[str] = mapped_column(String(48), nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="estimated", nullable=False)
    ph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ec_ds_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ash_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fixed_carbon_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_carbon_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nitrogen_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    phosphorus_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    potassium_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    surface_area_m2_g: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class BiomassRecord(Base):
    __tablename__ = "biomass_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    crop_type: Mapped[str] = mapped_column(String(48), nullable=False)
    field_area_ha: Mapped[float] = mapped_column(Float, nullable=False)
    fresh_biomass_t: Mapped[float] = mapped_column(Float, nullable=False)
    dry_biomass_t: Mapped[float] = mapped_column(Float, nullable=False)
    collectable_dry_t: Mapped[float] = mapped_column(Float, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class EconomicAssessment(Base):
    __tablename__ = "economic_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    kiln_type: Mapped[str] = mapped_column(String(32), nullable=False)
    biochar_yield_kg: Mapped[float] = mapped_column(Float, nullable=False)
    net_profit_inr: Mapped[float] = mapped_column(Float, nullable=False)
    roi_pct: Mapped[float] = mapped_column(Float, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CarbonAssessment(Base):
    __tablename__ = "carbon_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    crop_type: Mapped[str] = mapped_column(String(48), nullable=False)
    dry_biomass_kg: Mapped[float] = mapped_column(Float, nullable=False)
    stored_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    net_avoided_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    messages_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AuditLogEntry(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
