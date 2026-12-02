"""Persistent users columns, analysis_logs, and admin_settings schema migration.

Revision ID: 0002_persistent_admin_and_analyses
Revises: 0001_initial
Create Date: 2026-12-02
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_persistent_admin_and_analyses"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(bind, table: str) -> set[str]:
    insp = sa.inspect(bind)
    return {c["name"] for c in insp.get_columns(table)} if table in insp.get_table_names() else set()


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "users" in tables:
        ucols = _cols(bind, "users")
        if "phone" not in ucols:
            op.add_column("users", sa.Column("phone", sa.String(32), nullable=True))
        if "preferred_crop" not in ucols:
            op.add_column("users", sa.Column("preferred_crop", sa.String(64), nullable=True))
        if "is_active" not in ucols:
            op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        if "status" not in ucols:
            op.add_column("users", sa.Column("status", sa.String(24), nullable=False, server_default="active"))
        if "updated_at" not in ucols:
            op.add_column("users", sa.Column("updated_at", sa.String(64), nullable=True))

    if "analysis_logs" not in tables:
        op.create_table(
            "analysis_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.String(64), nullable=False),
            sa.Column("crop", sa.String(48), nullable=False),
            sa.Column("detected_crop_variety", sa.String(140), nullable=True),
            sa.Column("area_m2", sa.Float(), nullable=False),
            sa.Column("stubble_height_m", sa.Float(), nullable=False),
            sa.Column("moisture_content", sa.Float(), nullable=False),
            sa.Column("lcr", sa.Float(), nullable=False),
            sa.Column("scr", sa.Float(), nullable=False),
            sa.Column("dry_mass_kg", sa.Float(), nullable=False),
            sa.Column("biochar_yield_kg", sa.Float(), nullable=False),
            sa.Column("n_offset_pct", sa.Float(), nullable=False),
            sa.Column("p_offset_pct", sa.Float(), nullable=False),
            sa.Column("high_cn_flag", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("mode", sa.String(32), nullable=False),
            sa.Column("advisory_json", sa.Text(), nullable=True),
        )
    else:
        acols = _cols(bind, "analysis_logs")
        if "user_id" not in acols:
            op.add_column("analysis_logs", sa.Column("user_id", sa.Integer(), nullable=True))
        if "detected_crop_variety" not in acols:
            op.add_column("analysis_logs", sa.Column("detected_crop_variety", sa.String(140), nullable=True))
        if "advisory_json" not in acols:
            op.add_column("analysis_logs", sa.Column("advisory_json", sa.Text(), nullable=True))

    if "admin_settings" not in tables:
        op.create_table(
            "admin_settings",
            sa.Column("key", sa.String(80), primary_key=True),
            sa.Column("value", sa.Text(), nullable=False),
            sa.Column("description", sa.String(255), nullable=True),
            sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("admin_settings")
