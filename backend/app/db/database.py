"""
database.py - Unified SQLAlchemy 2.0 engine & persistent session management.
Supports PostgreSQL (via DATABASE_URL env var) and WAL-enabled SQLite at a stable
root-anchored path. Never drops tables or silently swallows database errors.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_PATH, ROOT_DIR

logger = logging.getLogger("biochar.database")


def get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        if env_url.startswith("postgres://"):
            return env_url.replace("postgres://", "postgresql://", 1)
        if env_url.startswith("sqlite:///") and not env_url.startswith("sqlite:////"):
            # Resolve relative sqlite URLs (e.g. sqlite:///./data/biochar.db) cleanly against ROOT_DIR
            rel_part = env_url[len("sqlite:///"):]
            p = Path(rel_part)
            if not p.is_absolute():
                abs_p = (ROOT_DIR / p).resolve()
                abs_p.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{abs_p.as_posix()}"
        return env_url

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DATABASE_PATH.as_posix()}"


DATABASE_URL = get_database_url()
_is_sqlite = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
    pool_pre_ping=not _is_sqlite,
)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA busy_timeout=5000;")
        finally:
            cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_health() -> None:
    """Fail loudly if the configured database cannot be queried."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def _ensure_column(conn, insp, table_name: str, col_name: str, sqlite_ddl: str, pg_ddl: str) -> None:
    cols = {c["name"] for c in insp.get_columns(table_name)}
    if col_name not in cols:
        ddl = sqlite_ddl if _is_sqlite else pg_ddl
        logger.info("Applying non-destructive column migration: %s.%s", table_name, col_name)
        conn.execute(text(ddl))


def _ensure_index(conn, insp, table_name: str, index_name: str, columns_sql: str, unique: bool = False) -> None:
    existing_names = {idx["name"] for idx in insp.get_indexes(table_name) if idx.get("name")}
    if index_name not in existing_names:
        uniq = "UNIQUE " if unique else ""
        conn.execute(text(f"CREATE {uniq}INDEX IF NOT EXISTS {index_name} ON {table_name} ({columns_sql})"))


def init_db() -> None:
    """Create missing tables safely (checkfirst=True) and run dialect-safe column upgrades."""
    import app.db.models  # noqa: F401

    try:
        Base.metadata.create_all(bind=engine, checkfirst=True)
        insp = inspect(engine)
        tables = set(insp.get_table_names())

        with engine.begin() as conn:
            if "users" in tables:
                _ensure_column(conn, insp, "users", "phone", "ALTER TABLE users ADD COLUMN phone VARCHAR(32)", "ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(32)")
                _ensure_column(conn, insp, "users", "organization", "ALTER TABLE users ADD COLUMN organization VARCHAR(180)", "ALTER TABLE users ADD COLUMN IF NOT EXISTS organization VARCHAR(180)")
                _ensure_column(conn, insp, "users", "region", "ALTER TABLE users ADD COLUMN region VARCHAR(120)", "ALTER TABLE users ADD COLUMN IF NOT EXISTS region VARCHAR(120)")
                _ensure_column(conn, insp, "users", "preferred_crop", "ALTER TABLE users ADD COLUMN preferred_crop VARCHAR(64)", "ALTER TABLE users ADD COLUMN IF NOT EXISTS preferred_crop VARCHAR(64)")
                _ensure_column(conn, insp, "users", "is_active", "ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1", "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE")
                _ensure_column(conn, insp, "users", "status", "ALTER TABLE users ADD COLUMN status VARCHAR(24) NOT NULL DEFAULT 'active'", "ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR(24) NOT NULL DEFAULT 'active'")
                _ensure_column(conn, insp, "users", "updated_at", "ALTER TABLE users ADD COLUMN updated_at VARCHAR(64)", "ALTER TABLE users ADD COLUMN IF NOT EXISTS updated_at VARCHAR(64)")
                _ensure_index(conn, insp, "users", "ix_users_email", "email", unique=True)

            if "analysis_logs" in tables:
                _ensure_column(conn, insp, "analysis_logs", "user_id", "ALTER TABLE analysis_logs ADD COLUMN user_id INTEGER REFERENCES users(id)", "ALTER TABLE analysis_logs ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
                _ensure_column(conn, insp, "analysis_logs", "detected_crop_variety", "ALTER TABLE analysis_logs ADD COLUMN detected_crop_variety VARCHAR(140)", "ALTER TABLE analysis_logs ADD COLUMN IF NOT EXISTS detected_crop_variety VARCHAR(140)")
                _ensure_column(conn, insp, "analysis_logs", "advisory_json", "ALTER TABLE analysis_logs ADD COLUMN advisory_json TEXT", "ALTER TABLE analysis_logs ADD COLUMN IF NOT EXISTS advisory_json TEXT")
                _ensure_index(conn, insp, "analysis_logs", "ix_analysis_logs_user_id", "user_id")
                _ensure_index(conn, insp, "analysis_logs", "ix_analysis_logs_created_at", "created_at")

        check_db_health()
    except Exception as exc:
        logger.exception("Database initialization or migration failed cleanly: %s", exc)
        raise
