# Development Progress Log — AgriBiochar Intelligence

---

## Phase 0 — Project Audit and Architecture *(Complete — 2026-11-24)*

### Objectives
Inspect the existing repository (`HEAD = ae096b1`), verify runtime behavior/routes/tests/build, inventory ML checkpoints and datasets, audit security/deployment/scientific honesty, and publish the Phase 0 architecture and roadmap documents before modifying product code.

### Verification Executed
- `backend\env\Scripts\python.exe -m pytest backend/tests -v`: **37 passed, 1 failed** (`test_analysis_is_saved_to_sqlite` failed with `KeyError: 0` due to uncommitted WIP `routers/dashboard.py` shadowing `GET /api/analyses`; ran in 71.18s; Gemini returned `503 UNAVAILABLE` and fell back cleanly).
- `cd frontend && npm run lint`: **0 errors, 7 warnings** (`oxlint` across 32 files).
- `cd frontend && npm run build`: **Failed** (`tsc -b`: `DashboardPage.tsx(119,150)` TS18048 `'percent' is possibly 'undefined'` and `EconomicsPage.tsx(8,69)` TS6133 unused `ReferenceLine`).
- `TestClient(app)` route probe: verified `/health` (200), `/api/model-info` (200), `/api/analyses` (200, returning `dict` instead of legacy `list`), `/api/dashboard-stats` (200); noted `chat.py` is imported in `main.py` but not mounted.

### Deliverables Created / Updated
- [`docs/PROJECT_AUDIT.md`](PROJECT_AUDIT.md) — complete audit of codebase, WIP state, dependencies, models, datasets, DB, security, and scientific issues.
- [`docs/FEATURE_STATUS.md`](FEATURE_STATUS.md) — implemented vs WIP vs missing vs data-blocked feature matrix.
- [`docs/SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md) — baseline & target software-only architecture diagrams + provenance contract.
- [`docs/TECHNICAL_DECISIONS.md`](TECHNICAL_DECISIONS.md) — ADRs 001–007.
- [`docs/IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md) — full Phases 0–17 execution plan + complexity estimates.
- [`docs/DEVELOPMENT_PROGRESS.md`](DEVELOPMENT_PROGRESS.md) — living phase log.

### Pending Approval
Awaiting user confirmation to begin **Phase 1** (including pre-Phase-1 cleanup of the uncommitted WIP breakages and `.env.example` secret exposure).

---

## Frontend Overhaul & Backend Stabilization *(Complete — 2026-11-24)*

### Features & Fixes Completed
- **Frontend UI System & Responsive Refactor:**
  - Replaced legacy stylesheet with layered semantic tokens (`tokens.css`, `reset.css`, `layout.css`, `primitives.css`, `features.css`) supporting light/dark themes, responsive breakpoints (`<=640px`, `<=900px`, `<=1120px`), `44x44px` touch targets, and accessible `Drawer`, `Tabs`, `FormField`, `Alert`, `Badge`, `Button`, `Card`, `EmptyState`, and `Skeleton` components.
  - Resolved `TS18048` (`DashboardPage.tsx`) and `TS6133` (`EconomicsPage.tsx`) build errors, eliminated `any` types across frontend pages, fixed `ImageViewer` keyboard/pointer split-slider, fixed `MetricDashboard` nested card and simulator formula drift, wired real `AbortSignal` cancellation (`api.ts`), removed `dangerouslySetInnerHTML` (`AssistantPage.tsx`), and wired `/terms` and `/privacy` in `router.tsx`.
- **Backend Security, Integrity & Router Fixes:**
  - Cleaned `.env.example` back to blank `GEMINI_API_KEY=` + `JWT_SECRET_KEY=` placeholders and synced `python-jose[cryptography]` and `bcrypt` into `backend/requirements.txt`.
  - Updated `backend/app/routers/auth.py` to use direct `bcrypt`, shared `DATABASE_PATH`, ephemeral dev JWT secret fallback when unset, and added `POST /api/auth/change-password`.
  - Preserved backwards-compatible `GET /api/analyses` (`list[AnalysisLog]`) and moved paginated filtering to `GET /api/analyses/paginated`.
  - Added EXIF metadata stripping on uploaded JPEG/PNG decode in `backend/app/main.py` and extended `BULK_DENSITY` / `HEIGHT_DEFAULTS` in `backend/app/config.py` + `spectral_gan.py` for `sugarcane`, `rice_husk`, and `unknown` crops (also fixing `spectral_gan.py` heuristic fallback to report `mode="demo"`).
  - Fixed PM2.5 unit scaling and net carbon accounting sign in `backend/app/routers/carbon.py`.
  - Upgraded `backend/app/routers/chat.py` to `google-genai` SDK with local markdown chunk retrieval over `docs/*.md` returning explicit `citations`, and mounted `chat_router` in `main.py`.
  - Added `backend/tests/test_routers.py` covering auth, biomass, economics, carbon math, dashboard/pagination, RAG chat, extended crops, and EXIF stripping.

### Verification Executed
- `backend\env\Scripts\python.exe -m pytest backend/tests -v`: **45 passed, 0 failed** (`58.80s`).
- `cd frontend && npm run lint` (`oxlint`): **0 errors, 0 warnings** across `48` files.
- `cd frontend && npm run build` (`tsc -b && vite build`): **Passed** (`5.22s`, `dist/assets/index-BxexQV72.css` `49.83 kB`, `dist/assets/index-Cwi_eoFq.js` `916.21 kB`).
- **Remaining Roadmap Phases:** Phases 2–17 (dedicated species classifier, YOLO bbox overlay in UI, lab-dataset ML regression + SHAP, Optuna optimizer, Biochar quality page, Leaflet geospatial map, SQLAlchemy/Alembic multi-entity migrations, Admin & Research dashboards, Playwright E2E, Docker/Postgres deploy, and 30-section academic report).

---

## Phases 2–17 — Full End-to-End Platform Completion *(Complete — 2026-11-25)*

### Implemented Modules
- **Phase 2 (Classification):** Trained EfficientNet-B0 classifier on grouped & SHA-1 deduplicated `agriculture_waste` patches (`Test Acc = 92.11%`, `Macro-F1 = 0.8725`), wired `backend/app/services/classification.py`, `/api/classify`, `/api/analyze`, and `ClassificationPage.tsx`.
- **Phase 3A & 3B (Detection & Segmentation):** Connected YOLO11n (`/api/detect`, `DetectionPage.tsx`, SVG box toggles in `ImageViewer.tsx`) and ResNet-50 U-Net (`/api/segment`, `SegmentationPage.tsx`); benchmarked 40 synthetic quadrants (`Dice 0.8076`, `IoU 0.6785`) and archived `detector_eval.json` honestly (`mAP@50 = 0.0281` 1-epoch baseline).
- **Phases 4–10 (Modeling, Simulation, Optuna, Quality, Economics, Carbon):** Delivered `train_biochar_yield.py` (`awaiting_experimental_dataset` honest contract), `/api/predict-biochar` + feature impact bars (`YieldPredictorPage.tsx`), `/api/simulate` + scenario table (`SimulatorPage.tsx`), `/api/optimize` Optuna TPE solver (`OptimizerPage.tsx`), `/api/quality/estimate` vs `/api/quality/lab` manual lab ledger (`QualityPage.tsx`), multi-scenario economics + break-even/kg (`EconomicsPage.tsx`), and direct fresh biomass override (`biomass.py`).
- **Phases 11–15 (Map, RAG, Relational DB/Alembic, Reports, Admin/Research):** Built Leaflet map & `/api/fields*` (`MapPage.tsx`), SQLAlchemy 2.0 ORM (`backend/app/db/models.py`) + Alembic migration (`0001_initial`), profile editing (`SettingsPage.tsx`, `ProfilePage.tsx`), CSV export & print hub (`ReportsPage.tsx`, `/api/reports/csv`), history delete controls (`HistoryPage.tsx`), and RBAC-protected admin telemetry & live model confusion matrix (`AdminResearchPage.tsx`, `/api/admin/overview`, `/api/research/metrics`).
- **Phases 16–17 (Tests, Containers, Capstone Docs):** Expanded backend (`49 passed`) & added Vitest component suite (`4 passed`), created `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `render.yaml`, and published 30-section capstone report & companion engineering docs under `docs/`.

---

## Scientific Gap Remediation & Model Calibration Upgrade *(Complete — 2026-12-01)*

### Key Engineering & Research Upgrades
- **YOLO11n Multi-Epoch Detector (`prepare_detector_clean.py`, `train_detector.py`):** Built deduplicated balanced 4-class set (`train=1118`, `val=242`, `test=342`) and trained 12 epochs (`imgsz=320`). Held-out test evaluation (`n=342`, `3,002` boxes) hit **`straw_residue` mAP@50 = `0.5220`** (`P=0.497`, `R=0.565`) and 4-class macro `0.1967` (`7.0×` over `0.0281` 1-epoch baseline).
- **ResNet-50 U-Net Real Straw Polygon Segmentation (`prepare_residue_masks.py`, `train_seg.py`, `eval_cv.py`):** Extracted SHA-1 deduplicated human-annotated straw polygons (`crop_residue` + `straw_rtpbz`: `train=400`, `val=102`, `test=204`) and calibrated decoder + head via Tversky+BCE loss (`mean val_dice=0.9286`). Held-out `test=204` images hit **`Dice = 0.9149`**, **`IoU = 0.8566`**, **`Precision = 0.9502`**, **`Recall = 0.8888`** (vs HSV heuristic `0.2682`, Otsu `0.2369`).
- **Agro-HSR Spectral GAN & Natural CubicSpline `970 nm` (`mat_hdf5_reader.py`, `train_gan.py`, `spectral_gan.py`):** Implemented pure-Python HDF5 v0 `.mat` cube extractor, upgraded `SpectralGenerator` to `LayerNorm`, retrained on valid canopy patches, and switched `970 nm` interpolation to natural `CubicSpline([940, 960, 980, 1000])` (`-28%` LOO MAE `0.01214` vs `0.01690` linear). Measured **31-band RMSE `0.0206 ± 0.0075`** across `8` Agro-HSR cubes (`0.0145` on held-out `Test_7, Test_8`), keeping explicit sweet-potato foliage-to-straw domain shift disclosure.
- **Laboratory Biochar Yield XGBoost + Native TreeSHAP (`ingest_lab_zenodo.py`, `train_biochar_yield.py`, `modeling.py`):** Ingested **`1,542` real published laboratory pyrolysis records** (`66` feedstocks, `139` references) from `DOI: 10.5281/zenodo.13645157` into `backend/data/lab/biochar_experiments.csv`. 5-fold CV achieved **`R² = 0.8608` (`MAE = 2.72%`, `RMSE = 4.39%`)**, agricultural crop-residue subset (`n=450`) achieved **`R² = 0.8890` (`MAE = 2.56%`)**, and unseen-species `GroupKFold` scored `R² = 0.5680`; `/api/predict-biochar` now runs `ml_predicted` mode with native XGBoost TreeSHAP attributions.
- **Stoichiometric Nutrient Grounding & Stubble Height Calibration (`config.py`, `pyrolysis.py`, `CaptureUploader.tsx`, `main.py`):** Replaced magic `omega`/`psi` constants with crop biochar N/P content mineralization mass balance vs regional basal demand (`120 kg N/ha`, `26 kg P/ha`) and added harvest-method calibration (`cut_method` presets cutting Monte Carlo stubble uncertainty from `±20%` down to `±5–12%`).

