# Agri-Residue Biochar & Crop Management Platform

A software-only implementation of the research paper:  
**"Agri-Residue-to-Resource: Smartphone-Based Spectral Reconstruction for Biochar Yield Forecasting and Crop-Residue Management"** (Divya et al., NCET).

---

> [!IMPORTANT]
> ### Section 0: Known Limitations, Domain Shifts & Critical Disclosures
> 1. **No Physical Laboratory Hardware**: No laboratory spectrometers, convective ovens, or retort pyrolysis kilns exist for this software implementation. All laboratory metrics are modeled via public datasets, empirical stoichiometry, and seeded synthetic baselines.
> 2. **Visible "Simulated" / "Estimated" Labels**: Every predicted yield, spectral band value, moisture estimation, and fertilizer offset across the web application, PDF reports, and documentation is explicitly marked as **"Estimated"** or **"Simulated"**.
> 3. **Paper Benchmark Targets vs. Measured Performance**: Benchmark figures reported in the research paper (e.g. Dice 0.932, Spectral RMSE 0.038, Pyrolysis $R^2 = 0.864$) represent aspirational targets. Because the original paper omitted exact train/test splits, confidence intervals, and retort hyperparameters, our software reports actual measured values as-is (see [`docs/results.md`](docs/results.md)).
> 4. **Residue Ground Truth Gap**: Public agricultural vision datasets (e.g. CropAndWeed) provide bounding boxes and masks for standing green crops and weeds, not post-harvest stubble or flat straw.
> 5. **Spectral Domain Shift**: Agro-HSR consists of living sweet potato vegetative canopies (strong chlorophyll absorption at 680 nm, steep red edge). Crop residue consists of senescent, desiccated lignocellulosic matter. Reconstructing stubble spectra from sweet potato data is an unvalidated domain shift.
> 6. **Circular Yield Validation**: Yield $R^2$ scores computed on synthetic data reflect mathematical self-consistency with stoichiometric formulas, not physical retort validation.
> 7. **Decision-Support Advisory**: The crop rotation and fertilizer advisory engine is designed for decision-support only and must be validated by a certified local agronomist before operational field execution.

---

## Features

- **Geometric & Color Calibration**:
  - Detects standard ID-1 reference card ($8.56\text{ cm} \times 5.398\text{ cm}$).
  - Computes homography perspective warp for metric orthorectification.
  - Applies Gray-World white balance normalization under varying sunlight.
  - Graceful fallback with warning flags if card is absent.
- **Residue Semantic Segmentation**:
  - ImageNet-pretrained ResNet-50 / MobileNetV2 U-Net architectures (`ml/train_seg.py`).
  - Adaptive colour-heuristic fallback ($2R - G - B$ Excess Red Index) for zero-setup demo mode.
  - Calculates Surface Cover Ratio (SCR).
- **RGB-to-Hyperspectral Reconstruction (400–1000 nm)**:
  - 31 discrete spectral bands at 20 nm intervals.
  - Interactive Plotly visualization with 680 nm lignin marker and 960–980 nm water absorption band.
  - Linear interpolation at 970 nm.
  - Estimates Moisture Content (MC) and Lignin-to-Cellulose Ratio (LCR).
- **Biochar Pyrolysis & Soil Stoichiometry**:
  - Retort biochar yield formulation with 1,000-iteration Monte Carlo uncertainty analysis ($\pm 20\%$ stubble height, $\pm 10\%$ MC, $\pm 10\%$ LCR).
  - Reports Low (P10), Central (P50), and High (P90) yield estimates.
  - Illustrative Nitrogen (N) and Phosphorus (P) chemical fertilizer offset percentages.
- **Agronomic Crop Rotation Advisory**:
  - Powered by Gemini 2.5 Flash with complete offline deterministic agronomic fallback.
  - **C:N Ratio Safety Guard**: Automatically sets high C:N flag and enforces legume rotation when $\text{LCR} > 1.4$ to prevent soil microbial nitrogen immobilization.
- **Production Web UI & PDF Export**:
  - Modern, warm responsive interface (TypeScript, React, Vite).
  - Side-by-side rectified image viewer with residue mask opacity slider.
  - Exportable, multi-page vector PDF report (ReportLab) with summary, parameters, and legal caveats.
- **Photo Quality & Impact Screening**:
  - Reports brightness, sharpness, contrast, and retake guidance for phone captures.
  - Accepts pyrolysis temperature and kiln type as explicit scenario inputs.
  - Shows screening estimates for stable biochar carbon and avoided burning emissions.

---

## Project Structure

```
agri-residue-project/
├── backend/
│   ├── app/
│   │   ├── config.py             # Global parameters, band definitions, formulas
│   │   ├── main.py               # FastAPI application endpoints
│   │   ├── schemas.py            # Pydantic v2 schemas
│   │   └── services/
│   │       ├── calibration.py    # Card detection, homography, white balance
│   │       ├── segmentation.py   # Residue segmentation and SCR computation
│   │       ├── spectral_gan.py   # RGB-to-Hyperspectral reconstruction
│   │       ├── pyrolysis.py      # Biochar yield & Monte Carlo uncertainty
│   │       ├── gemini_advisor.py # Gemini 2.5 Flash & deterministic fallback
│   │       └── report.py         # Vector PDF report generator (ReportLab)
│   ├── ml/
│   │   ├── train_seg.py          # Segmentation training (ResNet-50 / MobileNetV2)
│   │   ├── train_gan.py          # RGB-to-Spectral GAN training
│   │   ├── train_regression.py   # Yield regression models (RF, GBR)
│   │   └── eval_all.py           # Master benchmark evaluation script
│   └── tests/
│       ├── test_services.py      # Unit tests for all core services
│       ├── test_api.py           # End-to-end FastAPI endpoint tests
│       └── test_robustness.py    # Robustness under tilt, blur, shadows, missing card
├── frontend/
│   ├── src/
│   │   ├── api/api.ts            # Typed client API
│   │   ├── components/
│   │   │   ├── CaptureUploader.tsx # Mobile capture, drag-drop, parameter inputs
│   │   │   ├── ImageViewer.tsx     # 3-pane viewer with mask opacity slider
│   │   │   ├── MetricDashboard.tsx # Metrics grid with clear 'Estimated' tags
│   │   │   ├── SpectralChart.tsx   # Plotly 31-band spectral reflectance curve
│   │   │   ├── AdvisoryCard.tsx    # Crop rotation plan & C:N safety alerts
│   │   │   └── Nav.tsx             # Accessible navigation bar
│   │   ├── pages/
│   │   │   ├── AnalyzePage.tsx     # Main analysis interface
│   │   │   ├── MethodPage.tsx      # Math formulations and pipeline documentation
│   │   │   ├── AccuracyPage.tsx    # Real benchmark table & Section 0 gap list
│   │   │   └── LegalPages.tsx      # Terms of Service & Privacy Policy [DRAFT]
│   │   ├── App.tsx               # Client router
│   │   └── index.css             # Cohesive warm design tokens & utility styles
└── docs/
    ├── data_card.md              # Dataset provenance, roles, and download steps
    ├── architecture.md           # Mermaid pipeline architecture & math formulas
    ├── results.md                # Real measured evaluation results vs targets
    └── viva.md                   # Technical viva voce defense answers
```

---

## Quickstart

### Prerequisites
- Python 3.11+
- Node.js 18+

### 1. Environment Setup
Create a `.env` file in the root or `backend/` directory:
```bash
GEMINI_API_KEY=your_gemini_api_key_here  # Optional: runs offline fallback if omitted
```

Optional production settings:

```bash
CORS_ORIGINS=https://your-frontend.example,http://localhost:5173
DATABASE_PATH=data/analysis.sqlite3
```

The API rejects unsupported image MIME types, invalid parameters, and files over 20 MB.
Analysis requests are throttled per client to reduce accidental or abusive bursts. Uploaded
photographs are processed in memory and are not written to SQLite.

### 2. Backend Setup
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Backend runs at `http://localhost:8000`. Swagger API docs: `http://localhost:8000/docs`.

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.

---

## Testing & Quality Assurance

### Run Backend Unit, Integration & Robustness Tests
```bash
cd backend
python -m pytest tests/ -v --tb=short
```
*Current test suite: **49 passing tests** covering calibration, stoichiometry, Monte Carlo bounds, vision classification/detection/segmentation, modeling/Optuna/quality, economics scenarios, carbon math, geospatial fields, RAG citations, RBAC admin telemetry, PDF/CSV exports, EXIF stripping, and robustness under tilt, blur, shadows, and missing card.*

### Run Frontend Linter, Unit Tests & Production Bundle
```bash
cd frontend
npm run lint
npm test
npm run build
```

---

## Documentation Suite

- [**30-Section Academic Capstone Report**](docs/CAPSTONE_PROJECT_REPORT.md) (with UML Use-Case, Activity, Sequence, Class, and DFD Level 0/1 Mermaid diagrams)
- [**API Documentation**](docs/API_DOCUMENTATION.md)
- [**Database & Alembic Schema Guide**](docs/DATABASE_DESIGN.md)
- [**Model Cards & Benchmark Limitations**](docs/MODEL_DOCUMENTATION.md)
- [**Testing & QA Report**](docs/TESTING_REPORT.md)
- [**Deployment & Docker Guide**](docs/DEPLOYMENT_GUIDE.md)
- [**Feature Status Matrix**](docs/FEATURE_STATUS.md) & [**Development Progress Log**](docs/DEVELOPMENT_PROGRESS.md)

### CropAndWeed vegetation pretraining

The CropAndWeed repository can be used for vegetation pretraining. It labels
standing crops and weeds, not post-harvest residue, so the resulting checkpoint
is explicitly a residue proxy and not residue validation.

After running the official CropAndWeed `cnw/setup.py` under
`backend/data/cropandweed/`, prepare binary masks and train:

```bash
cd backend
python ml/prepare_cropandweed.py --source-dir data/cropandweed
python ml/train_seg.py --data-dir data/cropandweed_processed --epochs 30
```

This writes `checkpoints/seg_resnet50.pt`, which the API will load for
segmentation when PyTorch is available.

For the Render deployment, checkpoint files are intentionally excluded from Git
because they are generated artifacts and the segmentation checkpoint is larger
than GitHub's regular file limit. If these weights are not provisioned on the
backend host, the API explicitly uses the labelled estimation fallback.

### Run Evaluation Script
```bash
cd backend
python ml/eval_all.py
```
Regenerates [`docs/results.md`](docs/results.md) with measured latencies and metrics.

### Train the unified residue detector

The detector combines the compatible Roboflow exports prepared in
`data/roboflow_unified/`. The earlier experimental run used `fraction=0.1` and
completed only one epoch, so its metrics are not a production benchmark. Use
the reproducible trainer below for a complete run; it evaluates the untouched
test split after training:

```bash
cd backend
python ml/train_detector.py --epochs 50 --batch 16 --imgsz 640 --device cpu
```

For a quick smoke test only, pass a smaller `--fraction` and label the output
as an experiment. Do not expose a checkpoint to users unless its test
precision, recall, and mAP are reviewed and the detector is validated on
independent field photographs. The four source datasets have different label
taxonomies and the normalized `straw_residue` class is therefore a proxy,
not laboratory ground truth.

---

## API Endpoints

- `GET /health` — Health check and service status.
- `GET /api/model-info` — Inspect model versions, active mode (`full` vs `demo`), and disclosure notes.
- `POST /api/analyze` — Full multi-stage pipeline: calibration $\rightarrow$ segmentation $\rightarrow$ spectral reconstruction $\rightarrow$ pyrolysis estimation $\rightarrow$ advisory generation.
- `GET /api/analyses` — Returns recent analysis logs (inputs and derived metrics only; uploaded images are not stored).
- `POST /api/report` — Compiles analysis results into a formatted, downloadable PDF document.

### Analysis history

Successful analyses are recorded in a local SQLite database at
`backend/data/analysis.sqlite3`. The database stores the crop, field area,
stubble height, estimated residue and spectral metrics, biochar yield, nutrient
offsets, C:N warning flag, run mode, and UTC timestamp. Uploaded photographs
and generated base64 previews are never written to the database.

Set `DATABASE_PATH` in the environment to use a different SQLite file path.

### Interpretation and climate screening

The spectral profile is an RGB-to-spectral reconstruction, not a spectrometer measurement.
The photo-quality score is a capture diagnostic, not a model confidence probability. Users
can provide a moisture override, pyrolysis temperature, and kiln type (`retort`, `kontiki`,
or `batch`) to make scenario assumptions explicit.

Carbon sequestration and avoided-burning values are screening calculations based on visible
assumptions in the API response. They are not certified carbon-credit quantities and must
not be used for credit issuance without an approved methodology, laboratory feedstock
measurements, and independent verification.

---

## Defense & Viva Voce
Consult [`docs/viva.md`](docs/viva.md) for detailed responses to technical examiner questions, including satellite resolution comparisons, spectral super-resolution physics, soil nitrogen dynamics, and candid limitations disclosures.
