# Feature Status Matrix — AgriBiochar Intelligence

**Final Phase Update:** 2026-12-01  

| Module / Capability | Prompt Phase | Status | Implementation Location |
|---|---|---|---|
| **Codebase Audit & Roadmaps** | Phase 0 | **Completed** | `docs/PROJECT_AUDIT.md`, `docs/IMPLEMENTATION_ROADMAP.md`, `docs/SYSTEM_ARCHITECTURE.md`, `docs/TECHNICAL_DECISIONS.md` |
| **Responsive UI, Dark/Light Theme & Shell** | Phase 1 | **Completed** | `frontend/src/styles/*`, `Nav.tsx` (grouped dropdown + drawer), `router.tsx` (21 routes), `ThemeContext.tsx` |
| **Residue Image Classifier** | Phase 2 | **Completed & Benchmarked** | `backend/ml/train_classifier.py`, `services/classification.py`, `/api/classify`, `ClassificationPage.tsx` (Test Acc 92.11%, Macro-F1 0.8725) |
| **YOLO11 Object Detection** | Phase 3A | **Completed & Benchmarked** | `ml/prepare_detector_clean.py`, `services/detection.py`, `/api/detect`, `DetectionPage.tsx` (12-epoch `straw_residue` mAP@50 `0.5220`, 4-class macro `0.1967`) |
| **Semantic Segmentation & Scale** | Phase 3B | **Completed & Benchmarked (Real Masks)** | `ml/prepare_residue_masks.py`, `services/segmentation.py`, `/api/segment`, `SegmentationPage.tsx` (`0.9149 Dice / 0.8566 IoU` on 204 held-out residue masks) |
| **Biomass & Moisture Estimator** | Phase 4 | **Completed** | `routers/biomass.py` (`/api/biomass`), `BiomassPage.tsx` (FAO/IPCC `RPR_TABLE`, fresh/dry/collectable ±20% range, GJ energy) |
| **Biochar Yield Predictor & Explainability** | Phase 5 | **Completed & Benchmarked (1,542 Lab Runs)** | `ml/ingest_lab_zenodo.py`, `ml/train_biochar_yield.py`, `routers/modeling.py`, `YieldPredictorPage.tsx` (XGBoost + TreeSHAP 5-fold CV `R²=0.8608`, crop subset `0.8890`, `DOI: 10.5281/zenodo.13645157`) |
| **Virtual Pyrolysis Simulator** | Phase 6 | **Completed** | `routers/modeling.py` (`/api/simulate`, `/api/simulations`), `SimulatorPage.tsx` |
| **Optuna TPE Process Optimizer** | Phase 7 | **Completed** | `routers/modeling.py` (`/api/optimize`), `OptimizerPage.tsx` (TPE trials + 500 °C baseline comparison) |
| **Biochar Quality & Lab Assay Ledger** | Phase 8 | **Completed** | `/api/quality/estimate`, `/api/quality/lab`, `QualityPage.tsx` (`mathematical_estimate` vs `laboratory_measured`) |
| **Multi-Scenario Economics Engine** | Phase 9 | **Completed** | `routers/economics.py` (`/api/economics`), `EconomicsPage.tsx` (Conservative/Expected/Optimistic + break-even/kg) |
| **Carbon & Pollution Accounting** | Phase 10 | **Completed** | `routers/carbon.py` (`/api/carbon-impact`), `CarbonPage.tsx` (PM2.5/BC grams + net removal separation) |
| **Leaflet Geospatial Map** | Phase 11 | **Completed** | `routers/fields.py` (`/api/fields*`), `MapPage.tsx` (Interactive OpenStreetMap markers + regional aggregation) |
| **RAG AI Agricultural Assistant** | Phase 12 | **Completed** | `routers/chat.py` (`/api/chat` + `google-genai` + docs corpus RAG), `AssistantPage.tsx` (citations badges) |
| **Relational SQLAlchemy + Alembic & Auth** | Phase 13 | **Completed** | `db/database.py`, `db/models.py`, `alembic/versions/0001_initial_schema.py`, `routers/auth.py` (`/profile`, `/change-password`) |
| **History & PDF/CSV Reports Hub** | Phase 14 | **Completed** | `HistoryPage.tsx` (delete/filter), `/api/report` (PDF), `/api/reports/csv`, `ReportsPage.tsx` |
| **Admin RBAC & Research Dashboard** | Phase 15 | **Completed** | `routers/admin.py` (`/api/admin/overview`, `/api/research/metrics`), `AdminResearchPage.tsx` |
| **Automated Test Suites** | Phase 16 | **Completed** | `backend/tests/*` (`pytest`), `frontend/src/__tests__/app.test.tsx` (`vitest` + `oxlint`) |
| **Docker, Postgres, Render & Capstone Docs** | Phase 17 | **Completed** | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `render.yaml`, `docs/CAPSTONE_PROJECT_REPORT.md` |
