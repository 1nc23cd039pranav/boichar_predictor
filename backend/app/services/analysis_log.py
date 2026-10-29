"""SQLite persistence for analysis metadata and derived results."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import DATABASE_PATH


def _connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                crop TEXT NOT NULL,
                area_m2 REAL NOT NULL,
                stubble_height_m REAL NOT NULL,
                moisture_content REAL NOT NULL,
                lcr REAL NOT NULL,
                scr REAL NOT NULL,
                dry_mass_kg REAL NOT NULL,
                biochar_yield_kg REAL NOT NULL,
                n_offset_pct REAL NOT NULL,
                p_offset_pct REAL NOT NULL,
                high_cn_flag INTEGER NOT NULL,
                mode TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analysis_logs_created_at "
            "ON analysis_logs (created_at DESC)"
        )


def save_analysis(analysis: dict[str, Any]) -> int:
    initialize_database()
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO analysis_logs (
                created_at, crop, area_m2, stubble_height_m, moisture_content,
                lcr, scr, dry_mass_kg, biochar_yield_kg, n_offset_pct,
                p_offset_pct, high_cn_flag, mode
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                analysis["crop"],
                analysis["area_m2"],
                analysis["stubble_height_m"],
                analysis["spectral"]["moisture_content"],
                analysis["spectral"]["lcr"],
                analysis["segmentation"]["scr"],
                analysis["pyrolysis"]["dry_mass_kg"],
                analysis["pyrolysis"]["biochar_yield"]["central"],
                analysis["pyrolysis"]["n_offset_pct"],
                analysis["pyrolysis"]["p_offset_pct"],
                int(analysis["pyrolysis"]["high_cn_flag"]),
                analysis["mode"],
            ),
        )
        return int(cursor.lastrowid)


def list_analyses(limit: int = 50) -> list[dict[str, Any]]:
    initialize_database()
    bounded_limit = max(1, min(limit, 100))
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM analysis_logs ORDER BY created_at DESC LIMIT ?",
            (bounded_limit,),
        ).fetchall()
    return [dict(row) for row in rows]
