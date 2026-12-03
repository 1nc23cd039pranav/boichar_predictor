# AgriBiochar Intelligence Platform

A full-stack FastAPI + React + PyTorch/XGBoost + Groq AI platform implementing smartphone-based agricultural residue assessment, RGB-to-hyperspectral reconstruction, biochar yield prediction, carbon screening, and agronomic rotation advisory.

> [!IMPORTANT]
> ### Scientific Disclosures & Known Limitations
> 1. **Decision-Support & Screening Scope**: No physical spectrometer, drying oven, or pyrolysis reactor hardware is attached. Metrics produced from uploaded smartphone photos are labeled **"Estimated"** or **"Simulated"** across the UI, API responses, and PDF reports.
> 2. **Spectral Domain Shift**: `spectral_gan` is trained on Agro-HSR paired visible + 31-band hyperspectral cubes of living foliage (`overall_rmse_31bands = 0.0206 ± 0.0075`). Cross-domain transfer to dry post-harvest straw is an unvalidated domain shift without paired residue spectrometer measurements.
> 3. **Vision Benchmarks & Proxy Labels**: The segmentation model (`seg_resnet50.pt`, ResNet-50 U-Net) achieves `0.7404` Dice / `0.6663` IoU on 220 human-annotated residue & negative test images, while `detector_eval` reflects the balanced Roboflow test split (`straw_residue mAP@50 = 0.5232`, `overall mAP@50 = 0.2020`).
> 4. **Agronomic Guardrails**: Live AI crop-rotation advisories are validated deterministically — whenever `LCR > 1.4` (`high_cn_flag = True`), nitrogen-fixing legume rotation is enforced regardless of LLM output, and local agronomist consultation is recommended before field application.

---

## System Architecture & Features

### 1. Multi-Stage Field Analysis Pipeline (`POST /api/analyze`)
1. **Image Quality & Upload Hardening (`app/services/image_quality.py`)**: Validates MIME types, enforces 20 MB upload cap, strips EXIF metadata before processing, and computes exposure, sharpness, contrast, and retake guidance.
2. **Groq Vision Guard (`app/services/crop_vision.py`, `app/services/groq_client.py`)**: Uses Groq multimodal vision (`qwen/qwen3.8-27b` by default) in tandem with local CV/segmentation cues to verify agricultural crop/residue content, identify crop variety/residue type, and surface scene quality notes.
3. **Geometric & Color Calibration (`app/services/calibration.py`)**: Detects ISO/IEC 7810 ID-1 reference cards ($8.56 \times 5.398\text{ cm}$), computes homography orthorectification, and applies Gray-World white balance with graceful uncalibrated fallback.
4. **Residue Classification, Detection & Segmentation**:
   - **Classifier (`app/services/classification.py`)**: Multi-scale + flip-TTA EfficientNet-B0 (`residue_classifier.pt`) over 6 classes (`rice_straw`, `wheat_straw`, `maize_stover`, `sugarcane_trash`, `rice_husk`, `other_residue`).
   - **Detector (`app/services/detection.py`)**: YOLO11n (`checkpoints/roboflow_detector/weights/best.pt`) when available.
   - **Segmentation (`app/services/segmentation.py`)**: ResNet-50 U-Net (`seg_resnet50.pt`) with HSV Excess-Red heuristic fallback to compute Surface Cover Ratio (SCR).
5. **Hyperspectral Reconstruction (`app/services/spectral_gan.py`)**: Reconstructs 31 discrete bands (400–1000 nm at 20 nm steps, interpolating 970 nm from 960/980 nm) and estimates Moisture Content (MC) and Lignin-to-Cellulose Ratio (LCR).
6. **Pyrolysis Stoichiometry & Uncertainty (`app/services/pyrolysis.py`)**: Computes dry residue mass, kiln-adjusted biochar yield (`retort`, `kontiki`, `batch`), 1,000-iteration Monte Carlo P10/P50/P90 uncertainty bounds, and illustrative N/P offsets.
7. **Live Groq AI Advisory (`app/services/ai_advisor.py`)**: Calls Groq (`openai/gpt-oss-120b` by default) to generate tailored soil incorporation/biochar dosage and next-crop rotation advice with C:N safety enforcement and a deterministic offline fallback.
8. **Vector PDF & CSV Export (`app/services/report.py`, `GET /api/reports/csv`)**: Exports multi-page ReportLab PDF summaries and scoped analysis CSVs.

### 2. Agronomic & Modeling Modules
- **Lab Biochar Yield Predictor (`/api/predict-biochar`)**: XGBoost pipeline (`biochar_yield_xgb.joblib`) trained on **1,542** cleaned experimental slow/fast pyrolysis measurements across **66** feedstock groups (Zenodo DOI [`10.5281/zenodo.13645157`](https://doi.org/10.5281/zenodo.13645157)) with TreeSHAP feature attributions and empirical fallback.
- **Virtual Pyrolysis Simulator (`/api/simulate`, `/api/simulations`)**: 300–800 °C temperature sweeps with saved per-user scenarios.
- **Optuna Process Optimizer (`/api/optimize`)**: TPE multi-trial parameter search for yield, carbon stability, cost, or balanced score.
- **Biochar Quality & Carbon Screening (`/api/quality`, `/api/carbon-impact`)**: Literature-range biochar screening plus user-recorded laboratory properties, and screening carbon sequestration vs. open-field burning.
- **Biomass & Geospatial Field Registry (`/api/biomass`, `/api/fields`)**: Multi-crop residue availability calculator and farm plot registry with regional aggregation.

### 3. Authentication, Personal Multilingual Farm Chat & Database
- **Authentication (`/api/auth/*`, `frontend/src/context/AuthContext.tsx`)**:
  - Bcrypt password hashing + HS256 JWT (`JWT_SECRET_KEY`, persisted `.jwt_secret` fallback next to `DATABASE_PATH` if unset locally).
  - Public registration (`POST /api/auth/register`) strictly creates `farmer` accounts.
  - Farmer workspaces (`/dashboard`, `/history`, `/farm-chat`, `/reports`, `/fields`, `/simulations`, `/quality`, `/biomass`, `/carbon`) are isolated per authenticated `user_id` (or `user_id IS NULL` for anonymous runs).
- **Personal Multilingual Farm Chat (`/farm-chat`, `/api/farmer-chat/*`)**:
  - Strictly per-farmer conversation persistence (`ChatConversation`), grounded exclusively in that farmer's verified DB fields, analyses, and simulations with anti-hallucination guardrails and multilingual auto-detection (`English`, `हिन्दी`, `ਪੰਜਾਬੀ`, `मराठी`, `தமிழ்`, `తెలుగు`, `ಕನ್ನಡ`, `বাংলা`, `ગુજરાતી`, etc.).
- **Single-Admin Portal (`/admin`, `/api/admin/*`)**:
  - Dedicated administrator sign-in (`POST /api/admin/login`) seeded from `ADMIN_EMAIL` / `ADMIN_PASSWORD`.
  - Complete Farmer CRUD (`/api/admin/users`, `/api/admin/farmers`), suspend/activate controls, CSV export (`/api/admin/farmers/csv`), persisted platform settings (`admin_settings`), and `audit_logs`.
- **Database & Migrations (`backend/app/db/`, `backend/alembic/`)**:
  - SQLAlchemy 2.0 supporting WAL-enabled SQLite (`data/analysis.sqlite3`) in local dev and PostgreSQL (`DATABASE_URL`) in production.
  - Non-destructive startup schema/index checks (`init_db`) plus versioned Alembic migrations (`0001_initial` → `0002_persistent_admin_and_analyses` → `0003_sync_indexes`).

---

## Measured Model & Dataset Benchmarks

| Component | Dataset / Source | Measured Result |
|---|---|---|
| Residue Classifier (`EfficientNet-B0`) | Roboflow Agriculture Waste Valorization (CC BY 4.0, 373 test crops / 118 scenes) | Test Accuracy **93.83%**, Full-Scene Accuracy **97.46%**, Macro F1 **0.8848** |
| Residue Segmentation (`ResNet50-UNet`) | `backend/data/residue_seg/test` (220 polygon-annotated & negative images) | Dice **0.7404**, IoU **0.6663**, Precision **0.7809**, Recall **0.8441** |
| Residue Detector (`YOLO11n`) | `backend/data/detector_clean/test` (4 classes, CC BY 4.0) | Overall `mAP@50` **0.2020** (`straw_residue mAP@50` **0.5232**) |
| Spectral Reconstruction (`spectral_gan`) | Agro-HSR `Test_RGB` + `Test_Spec` ($n=8$ cubes) | 31-band RMSE **0.0206 ± 0.0075** |
| Lab Biochar Yield (`XGBoost`) | Zenodo `10.5281/zenodo.13645157` (`1,542` rows, `66` feedstocks) | 5-Fold $R^2$ **0.8668** (MAE **2.60%**) · GroupKFold $R^2$ **0.5678** · Crop Residue ($n=450$) $R^2$ **0.8910** |

Top experimental feedstock counts in `backend/data/lab/biochar_experiments.csv`: `rice_husk` (109), `manure` (104), `wood` (103), `maize_stover` (99), `rapeseed_stalk` (73), `sunflower_bagasse` (58), `algae` (57), `safflower_seed` (46), `wheat_straw` (39), `cotton_stalk` (38).

---

## Quickstart

### Prerequisites
- Python **3.11+**
- Node.js **18+**

### 1. Environment Variables
Copy `.env.example` to `.env` in the repo root (or `backend/`):
```bash
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
GROQ_VISION_MODEL=qwen/qwen3.8-27b

# Auth & Admin
JWT_SECRET_KEY=replace-with-strong-random-secret
ADMIN_EMAIL=admin@agribiochar.local
ADMIN_PASSWORD=replace-with-strong-admin-password

# Database & CORS
DATABASE_PATH=data/analysis.sqlite3
# DATABASE_URL=postgresql+psycopg://user:password@host:5432/dbname
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 2. Run Backend
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- API & Swagger docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 3. Run Frontend
```bash
cd frontend
npm install
npm run dev
```
- Frontend dev server: `http://localhost:5173` (or `frontend/.env` with `VITE_API_URL=http://localhost:8000`).

### 4. Docker Compose (Optional)
```bash
docker compose up --build
```
Deployment manifests are also provided in [`render.yaml`](render.yaml) (FastAPI backend + Render persistent disk) and [`frontend/vercel.json`](frontend/vercel.json).

---

## Project Structure

```text
boichar_predictor/
├── backend/
│   ├── alembic/                 # Alembic migrations (0001..0003)
│   ├── app/
│   │   ├── config.py            # Paths, Groq config, spectral & stoichiometry constants
│   │   ├── main.py              # FastAPI entrypoint, lifespan init, /api/analyze, /api/report
│   │   ├── schemas.py           # Pydantic v2 response/request contracts
│   │   ├── db/                  # SQLAlchemy ORM models, engine pragmas & init_db()
│   │   ├── routers/             # auth, admin, dashboard, farmer_chat, fields, biomass, carbon, modeling, vision
│   │   └── services/            # Groq vision/advisory/farmer_chatbot, calibration, CV models, spectral, pyrolysis, PDF
│   ├── ml/                      # Training, dataset prep & evaluation scripts
│   ├── tests/                   # API, router RBAC/DB, service, split & robustness tests
│   └── demo.py                  # Standalone CLI pipeline demo
├── frontend/
│   └── src/
│       ├── api/api.ts           # Typed backend client
│       ├── components/          # Nav, Uploader, ImageViewer, SpectralChart, AdvisoryCard, UI primitives
│       ├── context/             # AuthContext & ThemeContext
│       ├── pages/               # Farmer workspace, ML modules, Auth & /admin Console
│       └── __tests__/           # Vitest + React Testing Library specs
├── checkpoints/                 # Pretrained CV/GAN/XGBoost weights & *_eval.json metrics
├── data/                        # Runtime SQLite database (data/analysis.sqlite3)
├── docker-compose.yml
├── Makefile
├── render.yaml
├── .env.example
└── README.md
```

---

## Testing & Linting

### Backend
```bash
cd backend
ruff check app/ tests/ --select F,W
alembic check
python -m pytest tests/ -v --tb=short
```

### Frontend
```bash
cd frontend
npm run lint
npm test -- --run
npm run build
```
