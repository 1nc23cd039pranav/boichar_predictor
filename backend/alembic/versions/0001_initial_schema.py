"""Initial relational schema for AgriBiochar Intelligence.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-24
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("email", sa.String(255), nullable=False, unique=True),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("role", sa.String(32), nullable=False, server_default="farmer"),
            sa.Column("organization", sa.String(180), nullable=True),
            sa.Column("region", sa.String(120), nullable=True),
            sa.Column("created_at", sa.String(64), nullable=False),
        )

    if "fields" not in existing:
        op.create_table(
            "fields",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("name", sa.String(140), nullable=False),
            sa.Column("crop_type", sa.String(48), nullable=False),
            sa.Column("area_ha", sa.Float(), nullable=False),
            sa.Column("latitude", sa.Float(), nullable=False),
            sa.Column("longitude", sa.Float(), nullable=False),
            sa.Column("boundary_geojson", sa.Text(), nullable=True),
            sa.Column("soil_type", sa.String(48), nullable=True),
            sa.Column("soil_ph", sa.Float(), nullable=True),
            sa.Column("estimated_biomass_t", sa.Float(), nullable=False, server_default="0"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "pyrolysis_simulations" not in existing:
        op.create_table(
            "pyrolysis_simulations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("name", sa.String(140), nullable=False),
            sa.Column("feedstock_type", sa.String(48), nullable=False),
            sa.Column("feedstock_kg", sa.Float(), nullable=False),
            sa.Column("temperature_c", sa.Float(), nullable=False),
            sa.Column("residence_time_min", sa.Float(), nullable=False),
            sa.Column("heating_rate_c_min", sa.Float(), nullable=False),
            sa.Column("moisture_pct", sa.Float(), nullable=False),
            sa.Column("kiln_type", sa.String(32), nullable=False),
            sa.Column("predicted_yield_pct", sa.Float(), nullable=False),
            sa.Column("predicted_biochar_kg", sa.Float(), nullable=False),
            sa.Column("scenario_tag", sa.String(48), nullable=False, server_default="custom"),
            sa.Column("outputs_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "optimization_runs" not in existing:
        op.create_table(
            "optimization_runs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("objective", sa.String(64), nullable=False),
            sa.Column("feedstock_type", sa.String(48), nullable=False),
            sa.Column("feedstock_kg", sa.Float(), nullable=False),
            sa.Column("best_temp_c", sa.Float(), nullable=False),
            sa.Column("best_residence_min", sa.Float(), nullable=False),
            sa.Column("best_heating_rate", sa.Float(), nullable=False),
            sa.Column("expected_yield_pct", sa.Float(), nullable=False),
            sa.Column("estimated_cost_inr", sa.Float(), nullable=False),
            sa.Column("result_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "biochar_quality_assessments" not in existing:
        op.create_table(
            "biochar_quality_assessments",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("feedstock_type", sa.String(48), nullable=False),
            sa.Column("temperature_c", sa.Float(), nullable=False),
            sa.Column("source_type", sa.String(32), nullable=False, server_default="estimated"),
            sa.Column("ph", sa.Float(), nullable=True),
            sa.Column("ec_ds_m", sa.Float(), nullable=True),
            sa.Column("ash_pct", sa.Float(), nullable=True),
            sa.Column("fixed_carbon_pct", sa.Float(), nullable=True),
            sa.Column("total_carbon_pct", sa.Float(), nullable=True),
            sa.Column("nitrogen_pct", sa.Float(), nullable=True),
            sa.Column("phosphorus_pct", sa.Float(), nullable=True),
            sa.Column("potassium_pct", sa.Float(), nullable=True),
            sa.Column("surface_area_m2_g", sa.Float(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "biomass_records" not in existing:
        op.create_table(
            "biomass_records",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("crop_type", sa.String(48), nullable=False),
            sa.Column("field_area_ha", sa.Float(), nullable=False),
            sa.Column("fresh_biomass_t", sa.Float(), nullable=False),
            sa.Column("dry_biomass_t", sa.Float(), nullable=False),
            sa.Column("collectable_dry_t", sa.Float(), nullable=False),
            sa.Column("payload_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "economic_assessments" not in existing:
        op.create_table(
            "economic_assessments",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("kiln_type", sa.String(32), nullable=False),
            sa.Column("biochar_yield_kg", sa.Float(), nullable=False),
            sa.Column("net_profit_inr", sa.Float(), nullable=False),
            sa.Column("roi_pct", sa.Float(), nullable=False),
            sa.Column("payload_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "carbon_assessments" not in existing:
        op.create_table(
            "carbon_assessments",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("crop_type", sa.String(48), nullable=False),
            sa.Column("dry_biomass_kg", sa.Float(), nullable=False),
            sa.Column("stored_co2e_kg", sa.Float(), nullable=False),
            sa.Column("net_avoided_co2e_kg", sa.Float(), nullable=False),
            sa.Column("payload_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "chat_conversations" not in existing:
        op.create_table(
            "chat_conversations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("title", sa.String(180), nullable=False),
            sa.Column("messages_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "audit_logs" not in existing:
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("action", sa.String(80), nullable=False),
            sa.Column("resource_type", sa.String(64), nullable=False),
            sa.Column("resource_id", sa.String(64), nullable=True),
            sa.Column("detail", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    for tbl in (
        "audit_logs",
        "chat_conversations",
        "carbon_assessments",
        "economic_assessments",
        "biomass_records",
        "biochar_quality_assessments",
        "optimization_runs",
        "pyrolysis_simulations",
        "fields",
    ):
        op.drop_table(tbl)
