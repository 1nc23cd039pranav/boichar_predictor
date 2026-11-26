# Project Audit — AgriBiochar Intelligence

**Audit Date:** 2026-11-24  
**Repository:** `c:\Users\kanav\Downloads\boichar_predictor`  
**Git `HEAD` Baseline:** `ae096b1` ("feature", 2026-11-05)  
**Deployed Frontend:** `https://boichar-predictor.vercel.app/` (Vercel static SPA)  
**Deployed Backend:** `https://boichar-predictor.onrender.com` (Render FastAPI service)  
**Historical Reference:** An earlier Phase 0 snapshot from 2026-11-05 exists in [`AUDIT.md`](../AUDIT.md). This document captures the complete repository, runtime, ML, database, test, security, and working-tree state observed on 2026-11-24 before Phase 1 development begins.

---

## 1. Executive Summary & Working-Tree Finding

The committed baseline (`HEAD = ae096b1`) is a functioning research prototype featuring a single-page React/Vite UI and a 5-endpoint FastAPI backend supporting a 5-stage software estimation pipeline (ID-1 card calibration, residue segmentation via TorchScript ResNet-50 U-Net or HSV fallback, 31-band RGB-to-hyperspectral reconstruction/crop-adaptive synthesis, empirical/Monte-Carlo pyrolysis yield + screening impact calculations, and Gemini/rule-fallback advisory + ReportLab PDF export).

However, inspecting the local workspace revealed **uncommitted work-in-progress (WIP) modifications and untracked scaffold files** created during prior interrupted edits:

- **10 modified tracked files:** `.env.example`, `README.md`, `backend/app/main.py`, `backend/app/schemas.py`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/App.tsx`, `frontend/src/components/CaptureUploader.tsx`, `frontend/src/components/Nav.tsx`, `frontend/src/pages/AnalyzePage.tsx`.
- **Untracked scaffolds:** `docs/IMPLEMENTATION_ROADMAP.md`, `backend/app/routers/{__init__,auth,biomass,carbon,chat,dashboard,economics}.py`, `frontend/src/router.tsx`, `frontend/src/context/AuthContext.tsx`, and 11 TSX page files (`LandingPage`, `LoginPage`, `RegisterPage`, `DashboardPage`, `HistoryPage`, `BiomassPage`, `EconomicsPage`, `CarbonPage`, `AssistantPage`, `OptimizerPage`, `ProfilePage`).

These partial WIP changes currently **break both the backend API contract test and the frontend TypeScript build**, re-introduce a credential-shaped value into `.env.example`, introduce runtime crashes if newly added enum values (`sugarcane`, `rice_husk`, `unknown`) or `/api/chat` are exercised, and render unstyled pages because `frontend/src/index.css` was not updated.

No feature code was edited during Phase 0 so this audit reflects exact verified measurements.

---

## 2. Current Technology Stack (Verified)

| Layer | Committed (`HEAD`) | Uncommitted WIP Additions | Observed Versions / Runtime |
|---|---|---|---|
| **Frontend Core** | React 19.2.8, TypeScript ~6.0.2, Vite 8.3.0 | `react-router-dom` ^7.14.1, `lucide-react`, `recharts`, `react-hot-toast` | Node `v26.13.1`, npm `11.13.0` |
| **Styling & Charts** | Custom CSS (`frontend/src/index.css`), `plotly.js` ^4.1.2 / `react-plotly.js` | Recharts added; **no** Tailwind CSS, Shadcn/UI, React Hook Form, Zod, or Leaflet installed | Custom CSS tokens + partial Plotly/Recharts |
| **Linting** | `oxlint` ^1.81.0 (`frontend/.oxlintrc.json`) | Same | `npm run lint` |
| **Backend Core** | FastAPI `0.142.2`, Pydantic `2.13.5`, Uvicorn `0.54.0`, `python-multipart` | 6 router modules under `backend/app/routers/` | Python `3.14.3` (`backend/env/`) |
| **CV & ML** | OpenCV `5.0.0.93`, NumPy `2.5.3`, PyTorch `2.14.1`, Torchvision `0.29.1`, `segmentation_models_pytorch` `0.5.0`, Ultralytics, `h5py` `3.16.0`, `timm` `1.0.30` | Not installed yet: `scikit-learn`, `xgboost`, `shap`, `optuna`, `faiss` | CPU-only PyTorch runtime |
| **Advisory & PDF** | `google-genai` `2.28.0`, `reportlab` `5.0.1`, `matplotlib` `3.11.2` | `chat.py` attempts `import google.generativeai` (not installed / deprecated) | `GEMINI_MODEL` default in `config.py`: `gemini-3.5-flash` |
| **Database & Auth** | `sqlite3` (stdlib); **no** ORM, **no** auth | Raw `sqlite3` `users` table in `routers/auth.py`; `python-jose==3.5.0`, `passlib==1.9.5`, `bcrypt==5.0.0` installed locally (missing from `requirements.txt`) | No PostgreSQL, SQLAlchemy, or Alembic |
| **Testing & CI** | `pytest` `9.1.1`, `pytest-asyncio` `1.4.0`, `httpx` `0.28.1`, `ruff` `0.16.10`, GitHub Actions (`.github/workflows/ci.yml`) | No tests added for new routers or React components | No Vitest or Playwright configured |
| **Deployment** | `frontend/vercel.json` (SPA rewrite), `.vercel/project.json`, `Makefile` | None (`Dockerfile`, `docker-compose.yml`, `render.yaml` do not exist) | External Render + Vercel |

---

## 3. Baseline Test, Lint, Build, and Route Verification

Executed directly on 2026-11-24:

1. **Backend Test Suite (`backend\env\Scripts\python.exe -m pytest backend/tests -v`):**
   - **Result:** **37 passed, 1 FAILED** in `71.18s`.
   - **Failure:** `backend/tests/test_api.py::test_analysis_is_saved_to_sqlite` — `KeyError: 0` at `logs_response.json()[0]`.
   - **Root Cause:** `backend/app/routers/dashboard.py` registers `GET /api/analyses` returning `{"analyses": [...], "total": ...}` before `@app.get("/api/analyses")` in `backend/app/main.py` (which returns `list[AnalysisLog]`), breaking backwards compatibility.
   - **Notable Runtime Log:** `Gemini advisory attempt 1 failed: 503 UNAVAILABLE` during API test; deterministic template fallback kept the endpoint at `200 OK` (though contributing to the 71s test duration alongside PyTorch warm-up).
   - **Warnings:** Python 3.14 emits `FutureWarning: torch.jit.load is not supported in Python 3.14+ and may break` and `google.genai.types` deprecation warning for `_UnionGenericAlias`.

2. **Frontend Lint (`cd frontend && npm run lint`):**
   - **Result:** **0 errors, 7 warnings** across 32 files (`oxlint`).
   - **Warnings:**
     - `src/context/AuthContext.tsx`: `only-export-components`, `set-state-in-effect`
     - `src/pages/HistoryPage.tsx`: `set-state-in-effect`
     - `src/pages/AssistantPage.tsx`: `purity` (`new Date()` calls)
     - `src/pages/EconomicsPage.tsx`: unused import `ReferenceLine`
     - `src/pages/AnalyzePage.tsx`: `set-state-in-effect`

3. **Frontend TypeScript & Vite Production Build (`cd frontend && npm run build`):**
   - **Result:** **FAILED** (`tsc -b` exit code 1).
   - **Errors:**
     - `src/pages/DashboardPage.tsx(119,150): error TS18048: 'percent' is possibly 'undefined'.`
     - `src/pages/EconomicsPage.tsx(8,69): error TS6133: 'ReferenceLine' is declared but its value is never read.`

4. **FastAPI Route Inspection (`TestClient(app)`):**
   - `GET /health` -> `200` (`{'status': 'ok', 'version': '0.1.0'}`)
   - `GET /api/model-info` -> `200` (`mode: 'full'` locally because gitignored `seg_resnet50.pt` and `spectral_gan.pt` exist on disk; `evidence.checkpoints.regression: False`; all 4 datasets `False`; all 3 validation gates report `blocked: ...`)
   - `GET /api/analyses` -> `200` returning `<class 'dict'>` (WIP shadowing bug; original spec expects `list[AnalysisLog]`)
   - `GET /api/dashboard-stats` -> `200` (from WIP `dashboard.py`)
   - Unmounted WIP module: `backend/app/routers/chat.py` is imported in `main.py` line 62 but not mounted via `app.include_router(...)`.

---

## 4. Existing Working Features vs. WIP Scaffolds

### Preserved Working Core Features (from `HEAD` + local assets)
1. **Multipart Image Upload & Validation (`main.py`):** 20 MB cap, MIME check (`image/jpeg`, `image/png`, `image/jpg`), OpenCV decode check, per-IP in-memory rate limiter (20 req/60s), auto-downscale to `MAX_IMAGE_DIMENSION = 1280`.
2. **Image Quality Diagnostics (`services/image_quality.py`):** Brightness, contrast, Laplacian sharpness scoring, retake warnings, and out-of-distribution (`score < 0.35`) flagging.
3. **Geometric & Color Calibration (`services/calibration.py`):** Gray-World / CLAHE normalization, Canny + contour approximation for ID-1 card (`8.56 × 5.398 cm`), RANSAC homography warp, pixels-per-cm scale, clean no-card fallback.
4. **Residue Segmentation (`services/segmentation.py`):** TorchScript ResNet-50 U-Net inference (resized to 256×256) when checkpoint exists, or fast HSV yellow-tan heuristic mask (`demo` mode) with overlay generation and Soil Cover Ratio (`SCR`).
5. **Spectral Reconstruction Service (`services/spectral_gan.py`):** 31 bands (400–1000 nm, 20 nm steps), interpolates 970 nm from 960/980 nm, evaluates 680 nm lignin marker, computes MC & LCR. *(See Scientific Issues regarding `mode="full"` labeling in fallback.)*
6. **Stoichiometric Pyrolysis & Screening Impacts (`services/pyrolysis.py`):** Volume/dry-mass/yield calculation with 1,000-iteration Monte Carlo uncertainty (`P10`/`P50`/`P90`), temperature (300–800 °C) and kiln (`retort`, `kontiki`, `batch`) scenario modifiers, N/P illustrative offsets, `LCR > 1.4` high C:N flag, carbon sequestration, avoided open burning (CO₂e, PM2.5, black carbon), indicative carbon income (INR), soil-type dose heuristics.
7. **Agronomic Rotation Advisory (`services/gemini_advisor.py`):** Deterministic `LCR > 1.4` legume enforcement prior to LLM call, `google-genai` structured JSON generation, deterministic rule-based template fallback on error/no-key.
8. **ReportLab PDF Export (`services/report.py`):** Generates downloadable PDF with embedded field/warped/overlay images, matplotlib spectral chart, yield table, advisory sections, model versions, and disclaimers.
9. **SQLite Logging (`services/analysis_log.py`):** Persists analysis summary metrics to `analysis_logs` (without retaining uploaded raw photos).
10. **Rich Analysis UI (`CaptureUploader`, `ImageViewer`, `MetricDashboard`, `SpectralChart`, `AdvisoryCard`, `AnalyzePage`):** Interactive crop cards, HTML5 Canvas synthetic sample generator, split-screen comparison slider, 3-pane viewer, opacity control, circular SVG gauges, interactive What-If simulator sliders, Web Speech read-out, lazy-loaded Plotly spectral chart, 3-tab advisory UI, PWA shell (`manifest.webmanifest`, `sw.js`).
11. **Standalone Informational Components (unwired in `HEAD`):** `AccuracyPage.tsx`, `MethodPage.tsx`, `LegalPages.tsx` (now linked partially via WIP `router.tsx`, except `LegalPages.tsx` which remains unrouted).

---

## 5. ML Models, Checkpoints & Dataset Audit

### On-Disk Checkpoints (`checkpoints/`, gitignored)
| Artifact | Size | Status | Scientific Reality / Gaps |
|---|---|---|---|
| `seg_resnet50.pt` | 130.56 MB | Present locally, excluded from Git | TorchScript ResNet-50 U-Net. `config.py` identifies it as `cropandweed-vegetation-proxy-v1` (standing crops/weeds, or synthetic `train_all.py` straw). **Not** validated on real post-harvest stubble segmentation masks. |
| `spectral_gan.pt` | 348.42 KB | Present locally, excluded from Git | TorchScript RGB-to-31-band generator. Trained on Agro-HSR (8 sweet-potato canopy samples) or synthetic data. Domain shift to senescent residue is unvalidated; if output range `<= 0.08`, runtime silently swaps to heuristic synthesis while setting `mode = "full"`. |
| `mc_lcr_head.pt` | Missing | Absent | Regression head referenced by `spectral_gan.py` and `evidence.py` (`False`) does not exist; heuristic formulas are used instead. |
| `roboflow_detector/weights/best.pt` | 21.21 MB | Untrained baseline (`1` epoch) | YOLO11n trained for 1 completed row in `results.csv` (`fraction=0.1`, `imgsz=320`, `time=1067s`): `precision=0.00701`, `recall=0.18127`, `mAP50=0.02808`, `mAP50-95=0.01667`. Not wired to `/api/analyze`. |
| `regression_summary.txt` | 84 B | Circular evaluation artifact | `Random Forest R2: 0.6134, MAE: 2504.97`; `Gradient Boosting R2: 0.6902, MAE: 2122.39`. Trained on synthetic points generated by `compute_yield()`, measuring self-consistency only; no trained sklearn/XGBoost model file is saved or loaded in serving code. |

### Local Datasets (`backend/data/`, gitignored except `splits/*.json`)
1. **`roboflow/` & `roboflow_unified/`:** Merged from 4 Roboflow Universe CC BY 4.0 datasets (`agriculture_waste`, `crop_residue`, `straw_rtpbz`, `weeds_crops`) -> `11,273` train, `2,408` val, `1,566` test images (`15,247` total) across 4 detection classes (`crop`, `weed`, `straw_residue`, `other`). **Does not contain species-level crop residue classification labels** (rice straw vs wheat straw vs maize stover vs sugarcane trash vs rice husk).
2. **`cropandweed/` & `cropandweed_download/`:** Annotations (`bboxes/`, `labelIds/`, `params/`) extracted, plus 5 `.tar` archives (`~3.19 GB` total) in `cropandweed_download/`. `cropandweed/images/` is not extracted yet. License (`LICENCE.txt`): **non-commercial academic research only** (AIT Austrian Institute of Technology GmbH; Steininger et al., WACV 2023).
3. **`agro_hsr_sample/`:** 8 paired `Test_1..8.jpg` + `.mat` hyperspectral cubes (sweet-potato canopy, 400–1000 nm). Full Agro-HSR (~8.25 GB) is not present locally.
4. **`synthetic/`:** 40 procedurally generated quadrant images and binary masks (`quad_0001..0040`).
5. **`splits/`:** 3 minimal CI JSON fixtures (`train.json`, `val.json`, `test.json`, 1 record each) tracked in Git for `test_splits.py`.

---

## 6. Database Schema & Persistence Audit

- **Database Engine:** SQLite (`DATABASE_PATH`, default `backend/data/analysis.sqlite3`). Not yet initialized in the workspace (`exists: False` before running tests; tests write to default SQLite path during `TestClient` execution).
- **Tables:**
  1. `analysis_logs` (`services/analysis_log.py`): `id`, `created_at`, `crop`, `area_m2`, `stubble_height_m`, `moisture_content`, `lcr`, `scr`, `dry_mass_kg`, `biochar_yield_kg`, `n_offset_pct`, `p_offset_pct`, `high_cn_flag`, `mode`. Indexed on `created_at DESC`.
  2. `users` (WIP `routers/auth.py`): `id`, `email`, `password_hash`, `name`, `role`, `created_at`. Separated connection helper (`_get_db()` instead of `DATABASE_PATH` config), **no** foreign key from `analysis_logs.user_id` to `users.id`, **no** ownership isolation on `GET /api/analyses`.
- **Missing Entities Required for Full Platform:** User profiles, saved fields (with manual coordinates/area), uploaded image metadata, classification/detection/segmentation records, biomass analyses, biochar yield predictions, pyrolysis simulations, optimization runs, biochar quality assessments (predicted + lab-measured), economic scenarios, carbon analyses, AI chat conversations, model versions, saved reports, and audit logs.

---

## 7. Security, Privacy, Integrity & Performance Issues

### Critical Security Issues
1. **Exposed API Key in `.env.example` (Urgent):** Uncommitted edit re-inserted `GEMINI_API_KEY="AQ.Ab8RN6IcQnDV00Y11VK8-yw_q75gblMavr1XYiVbG0Svux_NSQ"` into `.env.example`. Moreover, commits `657378d` and `03b161a` in Git history already committed this string. Must revoke/rotate this key immediately, revert `.env.example` to blank placeholder, and clean Git history if repository is public.
2. **Hardcoded Fallback JWT Secret (`routers/auth.py` line 21):** Uses static fallback `"agribiochar-secret-key-change-in-production-2024"` if `JWT_SECRET_KEY` env var is unset.
3. **Password Hashing Dependency Risk:** `routers/auth.py` uses `passlib==1.9.5` with `bcrypt==5.0.0`, neither of which is listed in `backend/requirements.txt` (`bcrypt 5.0` frequently breaks older passlib handlers or 72-byte behavior without tested verification).
4. **Unauthenticated Global Data Exposure:** `GET /api/analyses` and WIP `GET /api/dashboard-stats` return all database rows without user authentication or ownership checks.
5. **Unstripped Image EXIF / GPS Metadata:** Uploaded smartphone JPEGs are decoded with `cv2.imdecode`, which generally drops EXIF on OpenCV pixel re-encode, but EXIF stripping and privacy consent around third-party Gemini transmission should be enforced explicitly.
6. **Client-Trusted PDF Generation (`POST /api/report`):** Accepts arbitrary JSON payload from client and renders it directly into PDF rather than verifying saved record or bounds server-side.
7. **In-Memory Rate Limiter:** `_request_times` dict is single-process only; lost on worker restart and ineffective behind multi-worker Gunicorn/Uvicorn.

### Scientific Honesty & Consistency Bugs
1. **Silent `mode="full"` Claim on Heuristic Fallback (`services/spectral_gan.py:262-264`):** When `_spectral_model` is unavailable or returns degenerate flat spectra, `_crop_adaptive_spectrum(...)` runs and overwrites `mode = "full"` instead of `"demo"`.
2. **Hardcoded Values in UI (`frontend/src/components/AdvisoryCard.tsx:24, 195-210`):** Displays static `estCo2eTons = 9.45` and static fertilizer ranges (`40–65 kg/ha`, `18–30 kg/ha`, `+18% to +35%`) regardless of actual predicted yield!
3. **Divergent Formulas Between Frontend Simulator & Backend (`MetricDashboard.tsx:39-47` vs `config.py:92-99`):** Frontend interactive simulator hardcodes `simBulkDensity = 65.0`, `0.04`/`0.02` offset multipliers capped at `35%`/`25%`, and omits temperature/kiln multipliers, while backend `config.py` uses crop-specific bulk densities, `OMEGA=0.25`/`PSI=0.08` capped at `60%`/`50%`, and temperature/kiln factors.
4. **`CropType` Enum Crash Risk (`schemas.py` vs `config.py`):** WIP `schemas.py` added `sugarcane`, `rice_husk`, `unknown`, which are missing from `BULK_DENSITY` (`config.py`) and `compute_yield()` (`pyrolysis.py`), causing `ValueError` (HTTP 500) if submitted to `/api/analyze`.
5. **Deprecated SDK Mismatch (`routers/chat.py`):** Imports `google.generativeai` (not installed; `google-genai` 2.28.0 is installed).
6. **Hardcoded Independent Assumptions Across WIP Routers:** `routers/biomass.py`, `economics.py`, and `carbon.py` duplicate and diverge from crop density / emission / carbon price constants already centralized in `app/config.py`.

### Performance & Deployment Findings
1. **CPU Cold Start & Request Latency:** Loading PyTorch (`130 MB` ResNet-50 U-Net) on CPU + synchronous external Gemini API calls creates slow startup/test times (`71s` suite; Render free-tier 40–60s spin-down wake-up).
2. **Large Frontend Bundle:** Plotly.js (~multi-MB) even when lazy-loaded adds heavy build artifacts.
3. **Missing Container / Platform Configs:** No `Dockerfile`, `docker-compose.yml`, or `render.yaml` in repository; `.github/workflows/ci.yml` installs from unpinned `backend/requirements.txt`, which omits dependencies added locally.
4. **Python 3.14 Compatibility Risk:** `torch.jit.load` emits FutureWarning in Python 3.14.3; Render/Docker should standardize on Python `3.11` or `3.12` (matching `.github/workflows/ci.yml`).
