# Automated Testing & Verification Report — AgriBiochar Intelligence

**Verification Date:** 2026-11-25  
**Host Runtime:** Python `3.14.3` (`backend/env/Scripts/python.exe`), Node/Vite `8.3.2`, Vitest `5.1.1`, Oxlint `1.81.0`, Alembic + SQLAlchemy `2.0.58`  

---

## 1. Test Execution Summary

| Suite / Check | Scope Covered | Result | Elapsed |
|---|---|---|---|
| **Backend `pytest`** (`python -m pytest backend/tests -v`) | Calibration, pyrolysis Monte Carlo math, spectral heuristics, segmentation, Gemini fallback, EXIF stripping, auth/bcrypt/JWT/RBAC/profile, `/api/classify`, `/api/detect`, `/api/segment`, `/api/predict-biochar`, `/api/simulate`, `/api/optimize`, `/api/quality/*`, `/api/fields*`, `/api/economics`, `/api/carbon-impact`, `/api/chat`, `/api/report`, `/api/reports/csv`, `/api/admin/overview`, `/api/research/metrics`, robustness | **49 passed, 0 failed** (3 upstream third-party warnings) | `67.44s` |
| **Alembic Migration** (`alembic upgrade head`) | Relational schema creation (`0001_initial`) on SQLite | **Passed cleanly** (`-> 0001_initial`) | `< 2s` |
| **Frontend Static Linter** (`npm run lint` / `oxlint`) | All 61 frontend TS/TSX source files (116 rules) | **0 errors, 0 warnings** | `150ms` |
| **Frontend Unit & UI Tests** (`npm test` / `vitest run`) | `src/__tests__/app.test.tsx` (`Nav`, `YieldPredictorPage`, `ClassificationPage`, `SimulatorPage`) | **4 passed, 0 failed** | `4.63s` |
| **TypeScript + Vite Production Build** (`npm run build`) | Full project `tsc -b` + Vite bundle across all 21 routes (`2926` modules) | **Passed cleanly** | `5.23s` |

---

## 2. Backend Suite Breakdown (49 Cases)

- `backend/tests/test_api.py` (**6 passed**): `/health`, `/api/model-info`, SQLite persistence check, minimal `/api/analyze`, invalid crop HTTP 422 validation, ReportLab PDF generation (`POST /api/report`).
- `backend/tests/test_robustness.py` (**5 passed**): Missing reference card fallback, shadow degradation, blur sharpness warning, perspective tilt, end-to-end robustness request.
- `backend/tests/test_routers.py` (**11 passed**): Full auth lifecycle (`register`, `login-json`, `me`, `change-password`, `PATCH /api/auth/profile`), biomass RPR + bounds, economics + 3 scenarios + break-even, positive carbon removal & PM2.5 unit checks, dashboard stats + paginated history, RAG chat citations, extended crops (`sugarcane`, `rice_husk`, `unknown`) + EXIF stripping, `/api/classify` + unknown threshold gate, `/api/detect`, `/api/segment`, `/api/predict-biochar` + warnings, `/api/simulate` + DB persistence, `/api/optimize` (Optuna TPE), `/api/quality/estimate` vs `/api/quality/lab`, `/api/fields*` CRUD & regional summary, RBAC 403/200 `/api/admin/overview`, `/api/research/metrics`, `/api/reports/csv`.
- `backend/tests/test_services.py` (**26 passed**): Low-level unit invariants across calibration, pyrolysis math, Gemini fallback, LCR guardrail, spectral interpolation, segmentation, schemas.
- `backend/tests/test_splits.py` (**1 passed**): Train/val/test split leakage & disjointness verification.
