# Database Architecture & Migration Guide

AgriBiochar Intelligence uses **SQLAlchemy 2.0 ORM** (`backend/app/db/models.py`) paired with **Alembic** migrations (`backend/alembic/versions/0001_initial_schema.py`), plus legacy `analysis_logs` SQLite access preserved for backward compatibility.

---

## 1. Entity-Relationship Summary

```mermaid
erDiagram
    USERS ||--o{ FIELDS : owns
    USERS ||--o{ PYROLYSIS_SIMULATIONS : runs
    USERS ||--o{ OPTIMIZATION_RUNS : runs
    USERS ||--o{ BIOCHAR_QUALITY_ASSESSMENTS : logs
    USERS ||--o{ BIOMASS_RECORDS : records
    USERS ||--o{ ECONOMIC_ASSESSMENTS : creates
    USERS ||--o{ CARBON_ASSESSMENTS : computes
    USERS ||--o{ CHAT_CONVERSATIONS : stores

    USERS {
        int id PK
        string email UK
        string password_hash
        string name
        string role
        string organization
        string region
        string created_at
    }
    FIELDS {
        int id PK
        int user_id FK
        string name
        string crop_type
        float area_ha
        float latitude
        float longitude
        text boundary_geojson
        float estimated_biomass_t
    }
    ANALYSIS_LOGS {
        int id PK
        string created_at
        string crop
        float area_m2
        float scr
        float dry_mass_kg
        float biochar_yield_kg
        string mode
    }
```

## 2. Database Drivers & Environment Switching

- **Default Development & CI:** `sqlite:///data/analysis.sqlite3` (resolved automatically via `DATABASE_PATH` in `backend/app/config.py`).
- **Production PostgreSQL:** Set `DATABASE_URL=postgresql://user:pass@host:5432/agribiochar` (legacy `postgres://` URLs emitted by managed PaaS providers are rewritten automatically to `postgresql://` inside `get_database_url()`).
- **Non-Destructive Upgrades:** `init_db()` safely creates new tables and applies backward-compatible `organization`/`region` column checks onto pre-existing SQLite `users` tables without dropping legacy `analysis_logs`.

## 3. Running Alembic Migrations

```bash
cd backend
alembic upgrade head
```
