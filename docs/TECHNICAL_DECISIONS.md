# Technical Decisions & Architecture Decision Records (ADRs)

**Date:** 2026-11-24  
**Context:** Decisions governing the transformation of Biochar Predictor (`HEAD = ae096b1`) into **AgriBiochar Intelligence** under strict software-only and scientific-honesty constraints.

---

## ADR-001: Retain React 19 + Vite + TypeScript (Extend with React Router v7 & Tailwind CSS)
- **Context:** The Master Prompt lists Next.js or existing React framework. The existing frontend (`frontend/`) is React 19 + TypeScript + Vite 8 already configured and deployed on Vercel with working interactive Canvas/Plotly/Web-Speech components and PWA shell.
- **Decision:** Keep **React 19 + Vite 8 + TypeScript**. Use **React Router v7** for multi-page client routing (preserved via `frontend/vercel.json` SPA rewrites), integrate **Tailwind CSS** alongside existing agricultural CSS tokens, and adopt **React Hook Form + Zod**, **Recharts**, and **Leaflet (`react-leaflet`)**.
- **Rationale:** Rewriting into Next.js App Router would discard tested Vite tooling and break working client canvas/browser flows without adding server-side value (ML inference must stay in Python/FastAPI regardless). Extending Vite preserves 100% compatibility and existing Vercel deployment.

## ADR-002: Database Evolution — SQLAlchemy 2.0 + Alembic (SQLite Dev/CI, PostgreSQL Prod)
- **Context:** Existing persistence uses raw `sqlite3` with one table (`analysis_logs`); WIP edits added an unlinked `users` table. Full capstone scope requires 15+ relational entities, ownership isolation, migrations, and optional managed PostgreSQL (`DATABASE_URL`).
- **Decision:** Introduce **SQLAlchemy 2.0** ORM models and **Alembic** migrations configured via `DATABASE_URL` (automatically supporting SQLite for zero-config local/pytest execution and PostgreSQL for Render/Supabase/Docker deployment). Preserve `/api/analyses` legacy list shape (or version cleanly under `/api/v1/` while keeping `/api/analyses` compatible with existing tests).
- **Rationale:** Avoids blocking local/CI development on a live Postgres server while enabling production-grade relational integrity, migrations, and Postgres deployment.

## ADR-003: Authentication & Password Security — Native `bcrypt` / `pwdlib` + PyJWT / `python-jose`
- **Context:** WIP `routers/auth.py` used `passlib==1.9.5` alongside `bcrypt==5.0.0`, omitted both from `requirements.txt`, and used a hardcoded fallback JWT secret. `passlib` is unmaintained and prone to `bcrypt>=4.1` incompatibility.
- **Decision:** Replace `passlib` with `pwdlib[argon2,bcrypt]` or direct `bcrypt` (`argon2-cffi` / `bcrypt`), require an explicit `JWT_SECRET_KEY` (generating an ephemeral dev key with startup warning rather than committing a weak static literal), implement Bearer JWT access tokens + role-based FastAPI dependencies (`get_current_user`, `require_roles("admin")`), and enforce row-level `user_id` ownership checks on private analyses, fields, simulations, and reports.

## ADR-004: Clean Up Before Building — Resolve WIP Regressions First in Phase 1 Setup
- **Context:** Prior interrupted edits left uncommitted breaking changes (`test_analysis_is_saved_to_sqlite` failing, `tsc -b` failing, `.env.example` contaminated with a credential string, `schemas.py` crashing `pyrolysis.py` on new enum variants, `chat.py` importing an uninstalled library, unstyled TSX scaffolds).
- **Decision:** Immediately at the start of Phase 1 implementation:
  1. Restore `.env.example` cleanly and advise immediate revocation/rotation of the previously exposed key (noting commit history exposure in `657378d`/`03b161a`).
  2. Separate legacy `/api/analyses` (`list[AnalysisLog]`) from paginated/authenticated `/api/v1/analyses` (or query-parameterized routes) so all 38 baseline tests pass continuously.
  3. Centralize all UI/backend defaults, RPR tables, bulk densities, emission factors, and cost benchmarks into `backend/app/core/assumptions.py` so `MetricDashboard`, `BiomassPage`, `EconomicsPage`, `CarbonPage`, and `pyrolysis.py` never disagree, and remove hardcoded placeholder numbers in `AdvisoryCard.tsx`.

## ADR-005: Scientific Honesty in ML Integration & Fallback Modes
- **Context:** Several datasets (species-level rice/wheat/maize/sugarcane residue classification, true post-harvest residue masks, field-paired residue hyperspectral cubes, experimental laboratory pyrolysis yields & biochar quality tables) are missing or only partially represented locally. Furthermore, `spectral_gan.py` currently sets `mode="full"` when falling back to `_crop_adaptive_spectrum`.
- **Decision:**
  1. Fix `spectral_gan.py` so heuristic synthesis strictly reports `mode="demo"` (estimated heuristic).
  2. Train and evaluate YOLO11 detection using the verified CC BY 4.0 `roboflow_unified` dataset (15,247 images across `crop`, `weed`, `straw_residue`, `other`) and wire real detections into `/api/analyze` + `ImageViewer`.
  3. Build full training/evaluation pipelines for classification (EfficientNet), segmentation (U-Net), regression/quality (XGBoost/RF + SHAP), and Optuna optimization; if an external verified dataset for a specific module (e.g. lab biochar quality or species residue classification) is unavailable locally, surface explicit `experimental / awaiting labeled dataset` states cleanly in the API and UI — **never** train on hidden synthetic targets disguised as lab validation or fabricate metrics.
  4. Standardize container/production Python version to **Python 3.11 / 3.12** (matching `.github/workflows/ci.yml`) and add ONNX/`torch.export` migration roadmap due to Python 3.14's `torch.jit.load` FutureWarning.

## ADR-006: AI Assistant via `google-genai` + Local Cited RAG
- **Context:** `google-genai` 2.28.0 is already installed and used in `gemini_advisor.py`; WIP `chat.py` imported `google.generativeai` without RAG or citations.
- **Decision:** Standardize on `google-genai`, index the repository's verified technical documentation (`docs/*.md`, assumptions table) into chunked embeddings/TF-IDF/FAISS retrieval (`ml`/`rag`), optionally retrieve the authenticated user's own saved DB analysis summary, return explicit source citations in responses, and fall back to citation-grounded deterministic answers when Gemini is unavailable/rate-limited (e.g., 503).

## ADR-007: Image Privacy, Metadata Stripping & Report Integrity
- **Context:** Smartphone photos contain EXIF GPS/device metadata; `POST /api/report` trusts client JSON blindly.
- **Decision:** Strip EXIF metadata cleanly on image ingestion using Pillow before CV processing/encoding, store only non-PII structured analysis metadata (or optional user-consented cloud/object references if configured), and support report generation from persisted server-side analysis IDs (`GET/POST /api/reports/{id}`) while preserving existing stateless `/api/report` payload validation.
