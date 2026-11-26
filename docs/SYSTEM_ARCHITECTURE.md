# System Architecture — AgriBiochar Intelligence

This document specifies both the **current baseline architecture** (as verified in Phase 0) and the **target software-only modular architecture** for AgriBiochar Intelligence.

---

## 1. Current Baseline Architecture (Committed `HEAD` + Active Pipeline)

```mermaid
flowchart LR
    U[Browser / Smartphone SPA<br/>React 19 + Vite + Plotly] -->|POST /api/analyze<br/>multipart JPEG/PNG + params| F[FastAPI Backend<br/>backend/app/main.py]
    F --> Q[Image Quality Check<br/>brightness, sharpness, OOD]
    Q --> C[Stage 1: OpenCV Calibration<br/>ID-1 Card + RANSAC Homography + Gray-World]
    C --> S[Stage 2: Segmentation<br/>TorchScript ResNet-50 U-Net OR HSV Fallback]
    S --> SP[Stage 3: Spectral Reconstruction<br/>31 bands 400-1000 nm / Crop-Adaptive Synthesis]
    SP --> PY[Stage 4: Pyrolysis Yield & Impact<br/>Empirical Stoichiometry + 1000x Monte Carlo]
    PY --> AD[Stage 5: Advisory Engine<br/>Deterministic LCR>1.4 Guard + Gemini / Template Fallback]
    AD --> DB[(SQLite: analysis_logs<br/>No user/field FK)]
    F -->|POST /api/report| PDF[ReportLab Vector PDF + Matplotlib Chart]
```

### Observed Characteristics
- **Deployment Split:** Static frontend hosted on Vercel (`frontend/vercel.json`); Python ML inference hosted separately on Render via `VITE_API_URL` / `VITE_BACKEND_URL`. All ML stays off Vercel Serverless Functions due to binary sizes (PyTorch/OpenCV) and execution limits.
- **Privacy Guarantee:** Uploaded images are processed in-memory (`cv2.imdecode` -> downscale `<= 1280px` -> NumPy arrays) and returned as transient compressed JPEG base64 previews without disk persistence.
- **Scientific Separation:** Pipeline stages explicitly append disclaimer strings (`*_note`, `simulated_label`, `evidence`), though several WIP/UI inconsistencies (noted in [`PROJECT_AUDIT.md`](PROJECT_AUDIT.md)) must be unified.

---

## 2. Recommended Target Software-Only Architecture

To transform the prototype into a modular, secure, research-grade multi-page platform **without breaking the existing React+Vite/FastAPI deployment**, we adopt a layered modular architecture:

```mermaid
flowchart TD
    subgraph Client["Frontend SPA (Vercel — React 19 + TypeScript + Vite + React Router v7)"]
        UI[Public & Auth Pages<br/>Landing, Login, Register, Analyze]
        TOOLS[Analytical Calculators<br/>Biomass, Simulator, Optuna Optimizer, Quality, Economics, Carbon, Map]
        DATAUI[Data & Governance Views<br/>Dashboard, History, Reports, AI RAG Assistant, Admin & Research]
    end

    subgraph API["FastAPI Modular Backend (Render / Railway / Docker)"]
        AUTH[Auth & RBAC<br/>Argon2/bcrypt + JWT + Dependencies]
        CV_SVC[CV Services<br/>EXIF Strip -> Quality Gate -> Calibration -> EfficientNet Cls -> YOLO11 Det -> U-Net Seg]
        ML_SVC[ML Services<br/>Spectral Reconstruction -> XGBoost/RF Yield + SHAP -> Quality Pred -> Optuna Optimizer]
        DOMAIN[Domain Engines<br/>Assumptions Registry, Biomass RPR, Virtual Pyrolysis, Techno-Economics, Carbon/IPCC]
        RAG[RAG Agricultural Assistant<br/>FAISS/Vector Retriever + docs/ Corpus + User History Context + Gemini]
        RPT[Export Services<br/>ReportLab Multi-Section PDF + CSV Export]
    end

    subgraph Storage["Persistence Layer"]
        SQL[(SQLAlchemy 2.0 + Alembic<br/>SQLite Dev / PostgreSQL + Optional PostGIS Prod)]
        ARTIFACTS[Model Checkpoints & Evaluation Artifacts<br/>Saved Models + Feature Metadata + Confusion Matrices]
    end

    Client -->|REST JSON + Bearer JWT| API
    AUTH --> SQL
    CV_SVC --> ARTIFACTS
    ML_SVC --> ARTIFACTS
    DOMAIN --> SQL
    RAG --> SQL
    RAG --> ARTIFACTS
    RPT --> SQL
```

---

## 3. Target Module & Directory Blueprint

Adapting the existing repository layout incrementally (preserving backward compatibility):

### Backend (`backend/app/`)
- `core/`: Security (`password.py`, `jwt.py`), configuration (`config.py`), centralized agronomic/economic/IPCC assumptions registry (`assumptions.py`), structured error handlers, middleware.
- `db/`: SQLAlchemy engine/session factory supporting `sqlite://` (dev/tests) and `postgresql+psycopg://` (prod), Alembic migration environment.
- `models/`: Normalized ORM entities (`User`, `Field`, `AnalysisRun`, `DetectionResult`, `BiomassEstimate`, `PyrolysisSimulation`, `OptimizationRun`, `QualityAssessment`, `EconomicScenario`, `CarbonAssessment`, `ChatSession`, `ChatMessage`, `ModelVersion`, `AuditLog`).
- `schemas/`: Versioned Pydantic v2 contracts strictly separating `source_type` (`user_measured`, `dataset_derived`, `ml_predicted`, `mathematical_estimate`, `simulated`).
- `services/`: Existing core pipeline services (hardened & preserved) + new domain, optimization, SHAP, RAG, and CSV/PDF export services.
- `api/routes/`: Cleanly versioned/namespaced routers (`auth`, `analysis`, `classification`, `detection`, `biomass`, `prediction`, `simulation`, `optimization`, `quality`, `economics`, `carbon`, `fields`, `history`, `reports`, `assistant`, `dashboard`, `admin`).

### Machine Learning (`ml/` / `backend/ml/`)
- Standalone training, preprocessing, and evaluation pipelines separated from web serving:
  - Dataset verification, deduplication, leak-free split generation (`ml/preprocessing/`)
  - Residue classifier training & confusion-matrix evaluation (`ml/classification/`)
  - YOLO11 detector full training & test-split eval (`ml/detection/`)
  - U-Net segmentation training & Dice/mIoU eval (`ml/segmentation/`)
  - Regression + Quality + SHAP explainability + Optuna benchmarking (`ml/biochar_prediction/`, `ml/explainability/`, `ml/optimization/`)
  - Reproducible evaluation generator producing JSON metrics + Markdown reports (`docs/results.md`) without fabricating metrics when datasets are missing.

### Frontend (`frontend/src/`)
- Typed API client (`src/api/`) with bearer-token interceptor and unified error typing.
- `AuthContext` + Protected/Role Route Guards (`farmer`, `researcher`, `admin`).
- Unified UI system (existing earthy agricultural tokens + responsive navigation shell + Tailwind utility integration + dark/light mode support).
- Charts via Recharts (lightweight analytical charts) + lazy-loaded Plotly / Leaflet modules so initial landing bundle stays fast on mobile connections.

---

## 4. Scientific Provenance & Data-Labeling Flow

Every quantitative field exposed by the backend follows a strict provenance contract so simulated, estimated, predicted, and measured numbers are never conflated:

1. **User-Provided Inputs:** Field area, GPS coordinates, measured lab moisture/pH/ash, crop yield, custom cost assumptions -> Tagged `source: "user_provided"`.
2. **Dataset / Literature Constants:** FAO/IPCC crop Residue-to-Product Ratios, bulk densities, emission factors -> Read from a single auditable Python module (`app/core/assumptions.py`), rendered in UI/reports with reference citation.
3. **Computer Vision Outputs:**
   - Classification -> Returns predicted class, softmax confidence, top alternatives, or `unknown / unsupported` if below confidence threshold.
   - Object Detection -> YOLO bounding boxes + confidence scores (`0` boxes safely handled).
   - Segmentation -> Pixel cover ratio (`SCR`) explicitly accompanied by disclaimer that pixel fraction `!=` field biomass without camera calibration/scale.
4. **ML Regression & Quality Models:** Predict biochar yield / quality **only** over validated feature ranges; out-of-range inputs trigger explicit extrapolation warnings alongside SHAP top contributing features.
5. **Mathematical Estimates & Simulations:** Empirical stoichiometry, Monte Carlo bounds (`P10`–`P90`), virtual reactor sweeps, economic scenarios (`conservative`/`expected`/`optimistic`), and screening carbon estimates (explicitly marked *not certified carbon credits / MRV*).
