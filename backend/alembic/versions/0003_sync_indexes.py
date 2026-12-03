"""Synchronize missing SQLAlchemy indexes across legacy and fresh databases.

Revision ID: 0003_sync_indexes
Revises: 0002_persistent_admin_and_analyses
Create Date: 2026-12-03
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_sync_indexes"
down_revision: Union[str, Sequence[str], None] = "0002_persistent_admin_and_analyses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX_SPECS: tuple[tuple[str, str, list[str], bool], ...] = (
    ("users", "ix_users_email", ["email"], True),
    ("analysis_logs", "ix_analysis_logs_user_id", ["user_id"], False),
    ("analysis_logs", "ix_analysis_logs_created_at", ["created_at"], False),
    ("fields", "ix_fields_user_id", ["user_id"], False),
    ("pyrolysis_simulations", "ix_pyrolysis_simulations_user_id", ["user_id"], False),
    ("optimization_runs", "ix_optimization_runs_user_id", ["user_id"], False),
    ("biochar_quality_assessments", "ix_biochar_quality_assessments_user_id", ["user_id"], False),
    ("biomass_records", "ix_biomass_records_user_id", ["user_id"], False),
    ("carbon_assessments", "ix_carbon_assessments_user_id", ["user_id"], False),
    ("economic_assessments", "ix_economic_assessments_user_id", ["user_id"], False),
    ("chat_conversations", "ix_chat_conversations_user_id", ["user_id"], False),
    ("audit_logs", "ix_audit_logs_user_id", ["user_id"], False),
)


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())
    for table, index_name, columns, unique in INDEX_SPECS:
        if table not in tables:
            continue
        existing = {idx["name"] for idx in insp.get_indexes(table) if idx.get("name")}
        if index_name not in existing:
            op.create_index(index_name, table, columns, unique=unique)


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())
    for table, index_name, _, _ in reversed(INDEX_SPECS):
        if table not in tables:
            continue
        existing = {idx["name"] for idx in insp.get_indexes(table) if idx.get("name")}
        if index_name in existing:
            op.drop_index(index_name, table_name=table)
