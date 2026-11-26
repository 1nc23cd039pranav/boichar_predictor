# Implementation Roadmap — AgriBiochar Intelligence

**Aligned with:** Master Development Prompt Phases 0–17 & Capstone Documentation  
**Updated:** 2026-11-24 (after verified Phase 0 repository audit)

---

## Guiding Execution Principles

1. **Preserve Working Functionality First:** Never break `/api/analyze`, `/api/report`, `/health`, `/api/model-info`, `/api/analyses`, or the 38 baseline pytest checks.
2. **One Approved Phase at a Time:** Complete implementation, tests, documentation updates, and verification report for each phase before proceeding.
3. **Dataset & Scientific Integrity:** Train/evaluate ML models only on verified datasets; label missing lab/spectral datasets honestly as experimental/blocked; never fabricate benchmarks or use random outputs as ML results.
4. **Software-Only Scope:** All calibration, estimation, simulation, and optimization operate cleanly on uploaded images, manual inputs, datasets, and math/ML models without physical IoT/reactor hardware.

---

## Phase Overview & Complexity Estimates

| Phase | Scope | Key Deliverables | Complexity | Est. Risk |
|---|---|---|---|---|
| **0** | Project Audit & Architecture | `PROJECT_AUDIT.md`, `IMPLEMENTATION_ROADMAP.md`, `SYSTEM_ARCHITECTURE.md`, `TECHNICAL_DECISIONS.md`, `FEATURE_STATUS.md` | Medium | Low *(Complete now)* |
| **1** | Hygiene Fix + Foundation, UI Design System, Auth & Routing | Clean `.env.example`, fix WIP build/test breakages, React Router v7 + Tailwind + Dark/Light theme, Auth/RBAC + full page shells, real DB Dashboard | High | Medium (CSS & route migration) |
| **2** | Residue Classification (CV) | Dataset audit/sourcing (6+ residue classes + Unknown), EfficientNet training/eval pipeline + OOD threshold + API/UI `/classification` | High | **High** (public datasets lack all 6 residue species labels) |
| **3** | Object Detection (YOLO) & Segmentation (U-Net) | Full YOLO11 training on `roboflow_unified` (`15.2k` imgs), wired bboxes in `/api/analyze` + `ImageViewer`, U-Net Dice/IoU eval & pixel-vs-field disclaimers | Medium-High | Medium (CPU training time vs subset/GPU) |
| **4** | Biomass & Moisture Estimation Module | Centralized `assumptions.py`, RPR biomass engine, manual moisture vs photo heuristic separation, uncertainty ranges, `/biomass` page + DB persistence + CSV | Medium | Low |
| **5** | Biochar Yield ML Regression + SHAP | Experimental dataset sourcing/schema, Linear/RF/XGBoost grouped CV pipeline, SHAP feature attributions, out-of-range warnings, `/predictor` UI | High | **High** (requires external published lab pyrolysis CSV) |
| **6** | Virtual Pyrolysis Simulator | Interactive multi-scenario simulator (Low/Med/High/Custom Temp, residence time, heating rate, moisture), validated domain bounds, save & compare scenarios | Medium | Low-Medium |
| **7** | Pyrolysis Process Optimization (Optuna) | Optuna single/multi-objective engine (yield, quality, cost/energy constraints), baseline comparison, constraint disclosures | Medium | Low-Medium |
| **8** | Biochar Quality Assessment Module | Quality prediction contracts (pH, EC, ash, C, N, P, K, SSA) gated on lab dataset + separate manual lab entry UI & quality comparison | Medium | **High** (requires lab quality dataset) |
| **9** | Economic Feasibility Calculator | Transparent cost/revenue engine, Break-even price, ROI, Payback, Conservative/Expected/Optimistic scenarios, editable assumptions + persistence | Medium | Low |
| **10** | Carbon & Environmental Impact Calculator | Fix `AdvisoryCard.tsx` hardcoding, IPCC/EPA breakdown (storage vs avoided burning vs transport/process vs net benefit, strict non-MRV label) | Medium | Low |
| **11** | Geospatial Residue Map | Leaflet (`react-leaflet`) UI, `Field` DB geometry/manual GPS & regional residue aggregation (no unvalidated satellite claims) | Medium | Low-Medium |
| **12** | AI Agricultural Assistant (RAG) | Migrate `chat.py` to `google-genai`, FAISS/vector RAG over `docs/*.md`, explicit citations, user-analysis grounding, chat history persistence | High | Medium |
| **13** | Full User Accounts & Relational Database | SQLAlchemy 2.0 + Alembic schema (15+ entities), Postgres + SQLite compatibility, profile/password update, EXIF stripping, ownership checks | High | Medium |
| **14** | History, Comparison & Full PDF/CSV Reports | Search/filter/compare/delete history, multi-section server-backed ReportLab PDF + CSV export with real computed outputs | Medium | Low |
| **15** | Admin & Research Dashboard | RBAC admin view (users, usage, logs, API status, audit trail) & research metrics view (live confusion matrices, SHAP, model comparisons) | Medium | Medium |
| **16** | End-to-End QA & Testing | Pytest (unit + integration + auth + upload), ML preprocessing/inference tests, Vitest component tests, Playwright E2E workflow | High | Medium |
| **17** | Production Deployment & Academic Capstone Docs | `Dockerfile`, `docker-compose.yml`, Render + Postgres + Vercel + cloud storage guide/verification, complete 30-section academic capstone docs + UML/DFDs | Medium-High | Medium |

---

## Detailed Phase-by-Phase Execution Plan

### Phase 0 — Audit & Architecture *(Current Phase)*
- Inspect entire codebase, git diffs, tests, build, datasets, checkpoints, deployment, and security.
- Deliver the 5 Phase 0 markdown docs under `docs/`.

### Phase 1 — Stabilization, UI Foundation, Auth & Multi-Page Shell
- **Hygiene First:** Restore `.env.example` (remove exposed key), fix `DashboardPage.tsx` & `EconomicsPage.tsx` TS errors, preserve `GET /api/analyses` list contract for backwards compatibility (mount paginated endpoint cleanly without shadowing), fix `spectral_gan.py` fallback mode labeling (`"demo"`), align `CropType` enum & `BULK_DENSITY`.
- **Foundation:** Install Tailwind CSS v4, `@hookform/resolvers`, `zod`, `react-hook-form`, `sqlalchemy`, `alembic`, `passlib`/`bcrypt` (or `pwdlib`). Implement core JWT auth + RBAC + SQLAlchemy base (`users` + `analysis_logs`).
- **UI & Pages:** Build responsive layout shell (desktop sidebar/top-nav + mobile menu + dark/light theme), wire all required pages (`Landing`, `Login`, `Register`, `Dashboard`, `Analyze`, `Accuracy`, `Method`, `Terms/Privacy`, and clean structured shells ready for Phases 2–15 without empty/dead links).
- **Gate:** `pytest` 100% passing, `npm run lint` 0 errors, `npm run build` 0 errors.

### Phase 2 — Residue Classification
- Audit/acquire publicly licensed images covering target residue classes (`rice straw`, `wheat straw`, `maize stover`, `sugarcane trash`, `rice husk`, `other`, `unknown`). If specific classes lack verified public samples, implement dataset curation scripts, train baseline classifier on available verified classes, document exact dataset coverage & confusion matrix, and return OOD/`unknown` for low confidence (< threshold) without fabricating scores.

### Phase 3 — Object Detection (YOLO) & Segmentation (U-Net)
- Train `yolo11n` via `backend/ml/train_detector.py` on full `roboflow_unified` (15,247 CC BY 4.0 images; evaluate on `test` split with precision, recall, mAP50, mAP50-95).
- Wire YOLO inference (`services/detection.py`) into `/api/analyze` + `ImageViewer.tsx` interactive bounding-box toggle.
- Document & display U-Net proxy metrics and pixel-vs-physical cover limitations cleanly.

### Phase 4 — Biomass & Moisture Estimation
- Centralize all crop RPR & bulk density values in `app/core/assumptions.py`.
- Implement full `/api/biomass` endpoint + persistence + CSV export + `BiomassPage.tsx` with calculation breakdown, uncertainty band, and explicit warning against raw RGB moisture accuracy.

### Phase 5 — Biochar Yield Prediction (ML Regression + SHAP)
- Source open peer-reviewed biochar pyrolysis dataset (e.g., Mendeley/Data-in-Brief/Kaggle experimental pyrolysis tables) with verified feedstock & temperature labels.
- Build Linear, Random Forest, XGBoost grouped cross-validation pipeline (`ml/biochar_prediction/`), compute real MAE/RMSE/R², integrate SHAP waterfall/bar attributions and out-of-range domain warnings into `/api/predict-biochar` and UI. *(If external CSV requires user download step, provide ingestion validator + clear unavailable/experimental gate rather than synthetic training.)*

### Phase 6 — Virtual Pyrolysis Simulator
- Create `/api/simulate` + `SimulatorPage.tsx` supporting temperature, residence time, heating rate, moisture, feedstock sweep comparisons (`Low`/`Medium`/`High`/Custom) with database-saved scenarios, comparative Recharts plots, and explicit *Software Simulation — Not Physical Digital Twin* banner.

### Phase 7 — Pyrolysis Process Optimization
- Add `optuna` optimization engine (`/api/optimize`) over the validated domain bounds for single/multi-objective priorities (Yield, Estimated Quality, Cost/Energy) + `OptimizerPage.tsx` trade-off visualization.

### Phase 8 — Biochar Quality Assessment
- Implement `QualityPage.tsx` and `/api/quality` supporting both ML prediction (where experimental quality training data is present) and separate manual laboratory measurement entry (pH, EC, ash, FC, C, N, P, K, BET surface area).

### Phase 9 — Economic Feasibility Calculator
- Refactor `economics.py` & `EconomicsPage.tsx` to include full cost inputs (collection, labor, transport, processing, energy, equipment depreciation, packaging), selling price, break-even price, ROI, payback period, and Conservative/Expected/Optimistic scenario table.

### Phase 10 — Carbon & Environmental Impact
- Fix `AdvisoryCard.tsx` hardcoded values to dynamically bind to computed analysis figures (or clearly omit if not run).
- Fix `carbon.py` math/sign conventions and separate carbon storage, avoided burning emissions, process/transport emissions, and net benefit, strictly distinguishing from verified MRV credits.

### Phase 11 — Geospatial Residue Map
- Install `leaflet` + `react-leaflet` + `@types/leaflet`. Build `MapPage.tsx` + `fields` CRUD API with manual GPS / polygon / area entry and regional aggregation overlay.

### Phase 12 — AI Agricultural Assistant (RAG)
- Rewrite `routers/chat.py` using `google-genai` + local document retriever (`FAISS` or vector/BM25 over `docs/`) + optional saved user analysis summary injection + explicit source citations + persistent conversation history.

### Phase 13 — User Accounts, Migrations & Database Hardening
- Complete Alembic migrations across all relational entities, EXIF stripping in image ingestion, password-change/profile endpoints, strict user-ID authorization across every endpoint.

### Phase 14 — History, Comparison & PDF/CSV Reports
- Build complete `HistoryPage.tsx` (search, crop/date filter, multi-run comparison, delete, reopen) + enhance ReportLab PDF and CSV exporters to include full user/field/biomass/yield/simulation/optimization/economic/carbon data.

### Phase 15 — Admin & Research Dashboard
- Build RBAC-protected `/admin` (usage telemetry, users, error/audit logs, model registry, API status) and `/research` dashboard (live evaluation metrics, dataset summaries, feature importance / SHAP charts).

### Phase 16 — End-to-End QA & Testing
- Pytest unit/integration/auth/upload/ML tests, frontend Vitest component tests, Playwright end-to-end user journey test (`Register -> Login -> Field -> Analyze -> Simulate -> Optimize -> Economics -> Carbon -> History -> PDF`).

### Phase 17 — Deployment & Complete Academic Documentation
- Add `Dockerfile`, `docker-compose.yml`, `render.yaml`, DB migration hook, CORS/HTTPS/object-storage configuration guide, and produce the complete 30-section academic capstone documentation folder (including Mermaid UML, use-case, sequence, activity, and DFD diagrams + verified results).
