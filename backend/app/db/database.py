"""
database.py - SQLAlchemy 2.0 engine & session management.
Supports SQLite (default local/CI) and PostgreSQL (via DATABASE_URL env var).
"""
from __future__ import annotations

import os
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_PATH


def get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        # Render / Heroku legacy postgres:// prefix compatibility
        if env_url.startswith("postgres://"):
            return env_url.replace("postgres://", "postgresql://", 1)
        return env_url
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DATABASE_PATH.as_posix()}"


DATABASE_URL = get_database_url()
_is_sqlite = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    pool_pre_ping=not _is_sqlite,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all ORM tables safely and apply non-destructive legacy column additions."""
    import app.db.models  # noqa: F401
    from sqlalchemy import inspect, text

    Base.metadata.create_all(bind=engine)
    try:
        insp = inspect(engine)
        if "users" in insp.get_table_names():
            cols = {c["name"] for c in insp.get_columns("users")}
            with engine.begin() as conn:
                if "organization" not in cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN organization VARCHAR(180)"))
                if "region" not in cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN region VARCHAR(120)"))
                if "preferred_crop" not in cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN preferred_crop VARCHAR(64)"))
                if "is_active" not in cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"))
    except Exception:
        pass
