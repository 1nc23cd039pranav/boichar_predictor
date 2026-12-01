# AgriBiochar Intelligence
## Complete Final-Year Engineering Capstone Report

**Project Title:** An Explainable AI-Based Agricultural Residue Characterization, Biomass Estimation and Biochar Production Optimization System  
**Architecture Profile:** 100% Software-Based Decision-Support Platform (Zero Physical Hardware Dependencies)  
**Frontend Target:** React 19 + TypeScript 6 + Vite 8 (Vercel Static Deployment)  
**Backend Target:** FastAPI + Python + SQLAlchemy 2.0 + Alembic + PyTorch / Optuna / ReportLab (Render / Docker Deployment)  

---

## 1. Title Page & Project Metadata

| Field | Specification |
|---|---|
| **Platform Name** | AgriBiochar Intelligence |
| **Core Workflows** | Photo Characterization, Species Classification, Object Detection, Mask Segmentation, Biomass & Moisture Screening, Biochar Yield Prediction, Virtual Pyrolysis Simulation, Optuna Process Optimization, Quality Ledger, Techno-Economics, Carbon Accounting, Geospatial Field Registry, RAG Assistant, PDF/CSV Reporting, Admin/Research Telemetry |
| **Target Agricultural Residues** | Rice straw, Wheat straw, Maize stover, Sugarcane trash, Rice husk, Other agricultural residues, Unknown / unsupported imagery |
| **Hardware Scope** | Software-only platform using public computer-vision datasets, stoichiometry, synthetic benchmarks, and manual laboratory entry forms |

---

## 2. Abstract

Agricultural crop-residue burning remains a severe seasonal contributor to fine particulate matter ($PM_{2.5}$), black carbon aerosols, and nutrient loss across grain-producing basins. Converting surplus residues into stable biochar via pyrolysis recovers soil carbon and offsets chemical fertilizer demand, yet farmers and researchers lack accessible software tools to quantify residue availability, compare kiln parameters, evaluate financial break-even points, and estimate net emissions before mobilizing field operations.

**AgriBiochar Intelligence** transforms a baseline residue prototype into a full-stack, research-oriented software decision-support platform. The system integrates computer-vision pipelines (ID-1 card scale calibration, EfficientNet-B0 species classification, Ultralytics YOLO11n object detection, ResNet-50 U-Net / HSV pixel segmentation), empirical stoichiometry with 1,000-sample Monte Carlo uncertainty propagation, a Bayesian **Optuna TPE** pyrolysis parameter optimizer, a multi-scenario techno-economic calculator, an avoided-burning vs. char-sequestration accounting engine, an interactive **Leaflet** field registry, a cited Markdown-grounded RAG agricultural advisor (`google-genai` + offline deterministic fallback), relational **SQLAlchemy + Alembic** persistence (SQLite in dev/CI, PostgreSQL in production), RBAC-protected telemetry, and automated PDF/CSV export workflows. All model outputs preserve strict provenance tags (`user_provided`, `dataset_derived`, `ml_predicted`, `mathematical_estimate`, `simulated`) and never overclaim physical laboratory validation where external experimental data are unavailable.

---

## 3. Introduction & Background

Post-harvest crop residues—including rice straw, wheat straw, maize stover, sugarcane trash, and mill-aggregated rice husk—represent abundant lignocellulosic biomass. In practice, narrow turnaround windows between cropping cycles drive open-field burning. Thermo-chemical slow pyrolysis stabilizes fixed carbon into recalcitrant biochar while supplying alkaline ash and soil porosity benefits when properly matched to crop rotation constraints (notably mitigating nitrogen immobilization when residue Lignin-to-Cellulose Ratio exceeds threshold values).

Providing early-stage quantitative visibility requires combining computer vision from ubiquitous smartphone imagery with agricultural engineering balances, uncertainty intervals, and transparent limits.

---

## 4. Problem Statement & Research Gap Analysis

Baseline prototypes in agricultural residue modeling frequently suffer from four systemic defects:
1. **Species-blind assumptions:** Pipelines assume fixed crop parameters without verifying uploaded imagery against trained multi-class classifiers or rejecting out-of-domain photos cleanly.
2. **Undisclosed synthetic/domain-shifted outputs:** Proxy neural weights (trained on standing crop foliage or sweet-potato spectra) or literature rules are presented without separating screening math from physical lab assays.
3. **Disconnected calculators:** Biomass estimators, pyrolysis curves, economics, carbon accounting, and reporting operate without unified relational persistence or shared parameter bounds.
4. **Incomplete engineering hygiene:** Hardcoded units, conflated mitigation vs. carbon sequestration pools, missing schema migrations, and non-responsive UIs limit capstone reproducibility.

---

## 5. Aim & Objectives

- **O1:** Audit and preserve all existing working baseline functionality (`/health`, `/api/analyze`, `/api/model-info`, `/api/analyses`, `/api/report`) while remediating security, unit-math, and build defects.
- **O2:** Train and integrate a multi-class **EfficientNet-B0** agricultural residue classifier (`rice_straw`, `wheat_straw`, `maize_stover`, `sugarcane_trash`, `rice_husk`, `other_residue`) with confidence-threshold `unknown` rejection using leak-free grouped splits on CC BY 4.0 data.
- **O3:** Connect **YOLO11n** bounding-box object detection and **ResNet-50 U-Net / HSV** segmentation with interactive UI overlays and honest disclosure of synthetic/baseline metrics.
- **O4:** Deliver end-to-end calculators and engines for Biomass RPR estimation, Biochar Yield Prediction + Attribution, Virtual Pyrolysis Simulation, Optuna Process Optimization, Biochar Quality Ledger, Multi-Scenario Economics, Carbon Accounting, Leaflet Field Mapping, RAG Assistant, RBAC Admin Telemetry, and CSV/PDF Reporting backed by normalized relational storage.
- **O5:** Validate system reliability with automated Python (`pytest`), JavaScript (`oxlint`, `vitest`), TypeScript/Vite build pipelines, and containerized deployment configurations.

---

## 6. Scope, Feasibility & Explicit Scientific Boundaries

- **Pure Software Boundary:** No IoT sensor nodes, microcontrollers, drone APIs, NIR spectrometers, muffle furnaces, or physical kiln hardware are required or simulated as real hardware.
- **Provenance Contract:** Every quantitative response explicitly marks whether values come from `user_provided` inputs, `dataset_derived` CV evaluations, `ml_predicted` weights, `mathematical_estimate` formulas, or `simulated` scenario sweeps.
- **No Unfounded MRV Claims:** Carbon sequestration and income outputs are non-certified screening estimates, never verified offset credits.

---

## 7. Literature Review & Comparative Matrix

| Domain Component | Literature Basis / Reference Concept | Platform Implementation | Observed Limitation / Honest Status |
|---|---|---|---|
| **Residue Classification** | Transfer learning on botanical & agricultural imagery (EfficientNet family) | EfficientNet-B0 on cropped Roboflow Agriculture Waste patches (`train_classifier.py`) | Trained on 4-epoch CPU subset (`train=985`, `val=166`, `test=152`), Test Acc **92.11%**, Macro-F1 **0.8725** |
| **Residue Detection** | Single-stage real-time object detectors (YOLOv8 / YOLO11) | Ultralytics `yolo11n` trained 12 epochs on `detector_clean` (`roboflow_detector/weights/best.pt`) | `straw_residue` **mAP@50 = 0.5220** (`n=2,158` test boxes); 4-class macro `0.1967` due to small `crop`/`other` subsets |
| **Residue Coverage** | Semantic segmentation (ResNet-50 U-Net) for Soil Cover Ratio | TorchScript U-Net trained on deduplicated `residue_seg` polygons (`segmentation.py`) | Real test (`n=204` images): **Dice 0.9149, IoU 0.8566** (vs HSV `0.2682`, Otsu `0.2369`) |
| **Hyperspectral Proxies** | RGB-to-spectral reconstruction (400–1000 nm; 970 nm water band, 680 nm absorption) | `LayerNorm` SpectralGAN + `CubicSpline` 970 nm (`spectral_gan.py`, `mat_hdf5_reader.py`) | Agro-HSR 31-band **RMSE 0.0206** (`Test_7/8 = 0.0145`); green foliage-to-straw domain shift remains |
| **Biomass RPR** | FAO & IPCC Crop Residue-to-Product Ratios | Centralized `RPR_TABLE` (`biomass.py`) across 6 classes + calibration cut presets | Regional defaults refined via harvest-method height calibration (`±5–12%`) |
| **Pyrolysis & Quality** | Slow-pyrolysis temperature / LCR / ash yield tradeoffs & Optuna TPE | XGBoost + native TreeSHAP trained on `1,542` Zenodo lab runs (`DOI: 10.5281/zenodo.13645157`) + Optuna TPE | 5-fold CV **R² = 0.8608** (`0.8890` on 450 crop residues); unseen-species `GroupKFold R² = 0.5680` |
| **Techno-Economics** | Smallholder retort / Kon-Tiki / batch kiln CapEx & OpEx modeling | Cost decomposition (`economics.py`), break-even price/kg & 3 sensitivity scenarios | Indicative 2024 INR defaults; local labor/market variation applies |

---

## 8. System Architecture Overview

```mermaid
flowchart TD
    USER["Browser Client (React 19 + TypeScript + Vite)\nLight/Dark Theme · Responsive Mobile Drawer"] -->|REST + Multipart + JWT Bearer| API["FastAPI Application (backend/app/main.py)\nRate Limiter + EXIF Strip + CORS"]

    subgraph CV["Computer Vision Services"]
        CAL["Calibration\nID-1 Card + RANSAC + Gray-World"]
        CLS["Residue Classifier\nEfficientNet-B0 + Unknown Gate"]
        DET["Object Detector\nYOLO11n BBoxes"]
        SEG["Segmentation\nResNet-50 U-Net / HSV"]
    end

    subgraph MODEL["Modeling & Advisory Engines"]
        SPEC["Spectral Proxy\n31 Bands (400-1000 nm)"]
        PYR["Pyrolysis & Yield\nMonte Carlo + XGBoost Contract"]
        OPT["Optuna TPE\nParameter Search"]
        QUAL["Quality Estimator\nScreening vs Lab Ledger"]
        ECON["Economics Engine\n3 Scenarios + Break-Even"]
        CARB["Carbon Accounting\nPM2.5/BC + CO2e Separation"]
        RAG["RAG Assistant\ngemma/gemini-2.5-flash + docs/*.md"]
        PDF["Exports\nReportLab PDF + CSV"]
    end

    subgraph STORE["Persistence & Artifacts"]
        DB[("SQLAlchemy 2.0 + Alembic\nSQLite Dev / PostgreSQL Prod")]
        CKPT[("checkpoints/\n.pt models & *_eval.json")]
    end

    API --> CV
    API --> MODEL
    CV --> CKPT
    MODEL --> CKPT
    API --> DB
    MODEL --> DB
```

---

## 9. Detailed Workflow & UML / DFD Diagrams

### 9.1 UML Use Case Diagram

```mermaid
flowchart LR
    Farmer(("Farmer / Producer"))
    Researcher(("Agricultural Researcher"))
    Admin(("System Administrator"))

    UC1["Upload Field Photo & Run Full Pipeline"]
    UC2["Classify / Detect / Segment Residue"]
    UC3["Estimate Biomass, Economics & Carbon"]
    UC4["Simulate Pyrolysis & Run Optuna Optimizer"]
    UC5["Log Lab Biochar Quality & Map Fields"]
    UC6["Query RAG Assistant & Export PDF/CSV"]
    UC7["Inspect Model Metrics & Manage Telemetry"]

    Farmer --> UC1
    Farmer --> UC3
    Farmer --> UC5
    Farmer --> UC6
    Researcher --> UC2
    Researcher --> UC4
    Researcher --> UC5
    Researcher --> UC7
    Admin --> UC7
```

### 9.2 End-to-End Activity Workflow

```mermaid
flowchart TD
    S(["Start: Field Photo Selected"]) --> V["Validate File <=20MB & Strip EXIF"]
    V --> Q["Compute Quality Metrics\n(Brightness, Sharpness, OOD Warnings)"]
    Q --> C{"ID-1 Card\nDetected?"}
    C -->|Yes| W["Apply Perspective Homography\n& Gray-World Illumination Correction"]
    C -->|No| F["Use Gray-World Unwarped Image\n& Flag Manual Scale"]
    W --> P1["Parallel CV Branch:\nEfficientNet-B0 Cls + YOLO11 Det + U-Net Seg"]
    F --> P1
    P1 --> SP["31-Band Spectral Reconstruction -> MC & LCR"]
    SP --> MC["1000-Iteration Monte Carlo Pyrolysis Balance"]
    MC --> LCR{"LCR > 1.4?"}
    LCR -->|Yes| LEG["Enforce High C:N Flag & Legume Rotation"]
    LCR -->|No| ADV["Standard Crop Rotation & Offset Plan"]
    LEG --> DB["Persist Numeric Summary in SQLite/PostgreSQL"]
    ADV --> DB
    DB --> RPT["Render Interactive UI + Download Vector PDF/CSV"]
    RPT --> E(["End"])
```

### 9.3 Analysis Request Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor U as User Browser
    participant FE as React AnalyzePage
    participant API as FastAPI /api/analyze
    participant CV as Vision Services
    participant ENG as Pyrolysis & Advisor
    participant DB as SQLite/PostgreSQL

    U->>FE: Select crop, params, and field image
    FE->>API: POST /api/analyze (multipart/form-data + AbortSignal)
    API->>API: Check 20/min rate limit, decode PIL, strip EXIF
    API->>CV: detect_and_calibrate() -> segment_field() -> classify_residue() -> detect_residues()
    CV-->>API: Calibrated pixels, SCR, class probs, YOLO bboxes
    API->>ENG: predict_spectrum() -> compute_yield(1000 MC) -> get_advisory()
    ENG-->>API: Spectral bands, yield P10/P50/P90, rotation plan
    API->>DB: save_analysis(numeric metrics only)
    API-->>FE: 200 OK JSON (AnalysisResponse + base64 previews)
    FE-->>U: Display interactive slider, bounding boxes, Plotly chart & PDF download
```

### 9.4 UML Class Diagram (Domain ORM Entities)

```mermaid
classDiagram
    class User {
        +int id
        +string email
        +string password_hash
        +string name
        +string role
        +string organization
        +string region
    }
    class FieldRecord {
        +int id
        +int user_id
        +string name
        +string crop_type
        +float area_ha
        +float latitude
        +float longitude
        +float estimated_biomass_t
    }
    class PyrolysisSimulation {
        +int id
        +int user_id
        +string name
        +string feedstock_type
        +float temperature_c
        +float predicted_yield_pct
        +float predicted_biochar_kg
    }
    class OptimizationRun {
        +int id
        +int user_id
        +string objective
        +float best_temp_c
        +float best_residence_min
        +float expected_yield_pct
    }
    class QualityAssessment {
        +int id
        +string feedstock_type
        +string source_type
        +float ph
        +float fixed_carbon_pct
        +float total_carbon_pct
    }
    User "1" --> "0..*" FieldRecord
    User "1" --> "0..*" PyrolysisSimulation
    User "1" --> "0..*" OptimizationRun
    User "1" --> "0..*" QualityAssessment
```

### 9.5 Data Flow Diagrams (DFD Level 0 & Level 1)

```mermaid
flowchart LR
    EXT_U[Farmer / Researcher / Admin] -->|Images, Field Params, Lab Assays| P0((0.0\nAgriBiochar Intelligence\nSystem))
    P0 -->|Yield Ranges, Scenarios, Charts, PDF/CSV Reports| EXT_U
    P0 -->|Prompt Context Optional| EXT_LLM[Gemini 2.5 API]
    EXT_LLM -->|Advisory / RAG Grounded Text| P0
```

```mermaid
flowchart TD
    IN([User Inputs & Imagery]) --> P1((1.0 Vision & Scale Pipeline))
    P1 -->|SCR, Class, BBoxes| P2((2.0 Spectral & Pyrolysis Model))
    P2 -->|Dry Mass, Biochar Range, LCR| P3((3.0 Optuna, Econ & Carbon Engines))
    IN -->|Field Coords, Cost & Assay Params| P3
    P3 -->|Records| D1[(D1: Analysis & Field Store)]
    P3 -->|Metrics| D2[(D2: Model Eval Artifacts)]
    D1 --> P4((4.0 Reporting, Map & RAG Advisory))
    D2 --> P4
    P4 --> OUT([PDF, CSV, Map & Cited Responses])
```

---

## 10. Dataset Engineering, Provenance & Splits

- **Classification Corpus:** `backend/data/roboflow/agriculture_waste` (CC BY 4.0). Raw annotations mapped deterministically: `Paddy Straw -> rice_straw`, `Wheat Straw -> wheat_straw`, `Corn Cobs -> maize_stover`, `SugarCane -> sugarcane_trash`, `Rice Husk -> rice_husk`, remaining botanical labels -> `other_residue`.
- **Leakage Prevention:** SHA-1 image content hashing deduplicates exact copies, and source-image group splitting (`_grouped_stratified_split` in [`backend/ml/train_classifier.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/ml/train_classifier.py)) keeps all cropped bounding-box patches from any photograph inside the exact same split (`train=985`, `val=166`, `test=152`).
- **Detection Corpus:** `backend/data/roboflow_unified` (merged 4-source CC BY 4.0 object detection labels: `crop`, `weed`, `straw_residue`, `other`).
- **Segmentation Benchmark:** `backend/data/synthetic` (40 synthetic quadrant RGB + ground-truth binary mask pairs for reproducible IoU/Dice verification when real stubble pixel masks are absent).
- **Laboratory Pyrolysis Contract:** `backend/ml/train_biochar_yield.py` checks `backend/data/lab/biochar_experiments.csv`; absent real experimental data, it writes `"status": "awaiting_experimental_dataset"` instead of training ML predictors on synthetic formula noise.

---

## 11. Module 1: Calibration & Image Quality Gate

Implemented in [`backend/app/services/calibration.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/services/calibration.py) and [`backend/app/services/image_quality.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/services/image_quality.py):
- Strips EXIF GPS/camera metadata during PIL decode in `main.py` and `vision.py`.
- Detects ISO/IEC 7810 ID-1 card dimensions ($8.56\text{ cm} \times 5.398\text{ cm}$, aspect ratio $\approx 1.586$) for perspective homography; falls back cleanly to Gray-World white balancing when absent.
- Evaluates exposure brightness, Laplacian variance sharpness, contrast, and out-of-distribution warnings.

---

## 12. Module 2: Residue Species Classification

Implemented in [`backend/ml/train_classifier.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/ml/train_classifier.py) and [`backend/app/services/classification.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/services/classification.py), exposed at `POST /api/classify` and integrated into `POST /api/analyze`:
- Fine-tunes ImageNet-pretrained `efficientnet_b0` with inverse-frequency capped class weights and label smoothing (`0.05`) over `160x160` patches.
- Applies configurable softmax probability threshold (default `0.45`): predictions below threshold are automatically reclassified to `"unknown"` (`is_supported: false`) so ambiguous inputs are not mislabelled.

---

## 13. Module 3: Object Detection & Semantic Segmentation

- **Detection (`detection.py`, `/api/detect`, `DetectionPage.tsx`):** Loads `checkpoints/roboflow_detector/weights/best.pt` via Ultralytics YOLO11n and returns normalized `[x1, y1, x2, y2]` coordinates rendered with interactive SVG bounding boxes on both `/detection` and `/analyze` (`ImageViewer.tsx`).
- **Segmentation (`segmentation.py`, `/api/segment`, `SegmentationPage.tsx`):** Executes TorchScript `seg_resnet50.pt` (ResNet-50 U-Net) or Excess-Red / HSV fallback (`mode="demo"`), reporting Surface Cover Ratio (`SCR`) alongside explicit warnings distinguishing image pixel area fraction from volumetric dry biomass.

---

## 14. Module 4: Spectral Reconstruction & Biochemical Proxies

[`backend/app/services/spectral_gan.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/services/spectral_gan.py) reconstructs 31 reflectance channels (400–1000 nm, 20 nm step), interpolates $R_{970} = 0.5(R_{960}+R_{980})$, and estimates Moisture Content ($\text{MC}$) and Lignin-to-Cellulose Ratio ($\text{LCR}$) for `wheat`, `rice`, `maize`, `sugarcane`, `rice_husk`, and `unknown`. Heuristic fallback properly reports `mode="demo"`.

---

## 15. Module 5: Biomass & Moisture Estimation

[`backend/app/routers/biomass.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/routers/biomass.py) (`POST /api/biomass`) uses FAO/IPCC screening Residue-to-Product Ratios (`RPR_TABLE`) across all 6 residue categories, supports direct fresh-biomass overrides, computes `fresh_biomass_t`, `dry_biomass_t`, `collectable_dry_t`, screening `estimated_biochar_potential_t`, GJ energy potential, and $\pm 20\%$ uncertainty intervals.

---

## 16. Module 6: Biochar Yield Predictor, Explainability & Virtual Simulator

- **Yield Predictor (`POST /api/predict-biochar`, `YieldPredictorPage.tsx`):** Loads `checkpoints/biochar_yield_xgb.joblib` if trained on a lab CSV (`source_type="ml_predicted"`), otherwise runs transparent response math (`source_type="mathematical_estimate"`), computes per-feature sensitivity impact deltas around `500 °C / 60 min`, and raises domain warnings when temperature `<300 °C` / `>800 °C` or moisture `>40%`.
- **Virtual Simulator (`POST /api/simulate`, `GET /api/simulations`, `SimulatorPage.tsx`):** Compares Low (`350 °C`), Medium (`500 °C`), High (`650 °C`), and user-defined schedules, plots `300–800 °C` yield vs. estimated fixed-carbon curves, and persists named scenarios in `pyrolysis_simulations`.

---

## 17. Module 7: Optuna TPE Process Optimizer & Biochar Quality Assessment

- **Optuna Optimizer (`POST /api/optimize`, `OptimizerPage.tsx`):** Executes bounded `TPESampler` Bayesian optimization across Temperature (`350–max_temp_c °C`), Residence Time (`20–120 min`), and Heating Rate (`5–30 °C/min`) supporting `balanced`, `maximize_yield`, `maximize_stability`, and `minimize_cost` objectives, comparing results against a `500 °C / 60 min` baseline and saving runs to `optimization_runs`.
- **Quality Ledger (`POST /api/quality/estimate`, `POST /api/quality/lab`, `GET /api/quality`, `QualityPage.tsx`):** Separates `mathematical_estimate` screening estimates (pH, EC, ash, fixed C, total C, N/P/K, BET surface area) from `laboratory_measured` rows submitted by researchers.

---

## 18. Module 8: Techno-Economic Modeling & Carbon/Pollution Screening

- **Techno-Economics (`economics.py`, `EconomicsPage.tsx`):** Computes annualized CapEx, labor, transport, collection, feedstock preparation, ignition energy, and bagging/packaging costs, reports `break_even_price_inr_per_kg`, and evaluates three sensitivity scenarios (**Conservative**, **Expected**, **Optimistic**).
- **Carbon & Air Quality Screening (`carbon.py`, `CarbonPage.tsx`):** Expresses $PM_{2.5}$ (`2.6 g/kg`) and black carbon (`0.38 g/kg`) consistently in grams (`net_avoided_pm25_g`, `net_avoided_black_carbon_g`), separates physical `net_carbon_removal_kg` (sequestered minus process emissions) from counterfactual open-burning avoidance (`net_avoided_co2e_kg`), and flags non-certified status.

---

## 19. Module 9: Geospatial Field Registry & Regional Aggregation

[`backend/app/routers/fields.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/routers/fields.py) (`GET/POST/DELETE /api/fields`, `GET /api/fields/regional-summary`) paired with Leaflet interactive mapping ([`frontend/src/pages/MapPage.tsx`](file:///c:/Users/kanav/Downloads/boichar_predictor/frontend/src/pages/MapPage.tsx)) allows farmers and planners to drop plot markers, compute crop-specific collectable biomass, and aggregate regional residue tonnages from user-supplied coordinates.

---

## 20. Module 10: RAG Agricultural Assistant & Advisory Engine

- **Rotation Safety Guard ([`gemini_advisor.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/services/gemini_advisor.py)):** Mandates nitrogen-fixing legume rotation whenever $\text{LCR} > 1.4$ (`high_cn_flag = True`) with deterministic offline fallback.
- **Cited RAG Chatbot ([`chat.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/routers/chat.py)):** Retrieves relevant top Markdown sections from `docs/*.md`, grounds `google-genai` responses (or offline synthesis when API keys are omitted/unavailable), and attaches verifiable `[{source, section}]` badges rendered in `AssistantPage.tsx`.

---

## 21. Database Schema & Alembic Migration Design

Defined in [`backend/app/db/models.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/app/db/models.py) and versioned via Alembic [`0001_initial_schema.py`](file:///c:/Users/kanav/Downloads/boichar_predictor/backend/alembic/versions/0001_initial_schema.py):
- `users` (including `role`, `organization`, `region`)
- `fields` (coordinates, area, GeoJSON boundary, soil metrics, biomass estimate)
- `pyrolysis_simulations`, `optimization_runs`, `biochar_quality_assessments`
- `biomass_records`, `economic_assessments`, `carbon_assessments`
- `chat_conversations`, `audit_logs`, plus legacy `analysis_logs`

Supports zero-config SQLite locally/CI and Postgres via `DATABASE_URL` env variable.

---

## 22. Security Architecture & RBAC Implementation

- Passwords hashed with `bcrypt` directly (`auth.py`).
- Stateless HS256 JWT tokens with explicit `JWT_SECRET_KEY` env loading and CSPRNG ephemeral fallback when unset.
- Strict RBAC dependency (`require_admin`) protecting `/api/admin/overview`.
- Sliding-window rate limiting on `/api/analyze` (`20 req / 60s`), 20 MB upload caps, MIME validation, and in-memory EXIF removal.

---

## 23. Frontend Architecture, Design System & UX Accessibility

- Layered CSS token system (`tokens.css`, `reset.css`, `layout.css`, `primitives.css`, `features.css`) supporting dynamic Light and Dark themes (`ThemeContext`).
- Responsive mobile drawer (`Drawer.tsx`), accessible `44x44px` minimum controls, keyboard-navigable split slider (`ImageViewer.tsx`), and 21 registered routes cleanly compiled with strict TypeScript (`noUnusedLocals`, `verbatimModuleSyntax`).

---

## 24. Reporting & Data Export Pipelines

- **PDF Reports (`POST /api/report`):** ReportLab + Matplotlib renders multi-page analysis summaries containing imagery overlays, 31-band curves, Monte Carlo distributions, and disclaimers.
- **CSV & Print Hub (`GET /api/reports/csv`, `ReportsPage.tsx`):** Streams recorded `analysis_logs` as downloadable CSV alongside print-styled viewsheets.

---

## 25. Experimental Results & Honest Model Benchmarking

Every number below comes directly from artifact files emitted in `checkpoints/` during evaluation (`2026-12-01`):

| Model / Task | Dataset & Split | Measured Metric(s) | Status / Scope |
|---|---|---|---|
| **EfficientNet-B0 Classifier** (`classifier_eval.json`) | Roboflow Agriculture Waste CC BY 4.0 patches (SHA-1 & photo-grouped: `train=985`, `val=166`, `test=152`) | **Test Acc: 92.11%**, **Macro-F1: 0.8725**, Macro-Precision: **0.8473**, Macro-Recall: **0.9211** | Evaluated (`rice_straw` F1 `0.984`, `wheat_straw` F1 `0.977`, `maize_stover` F1 `0.852`, `sugarcane_trash` F1 `0.857`, `rice_husk` F1 `0.632`, `other_residue` F1 `0.933`) |
| **YOLO11n Detector** (`detector_eval.json`) | `detector_clean/test` (12-epoch CPU on balanced 4-class set: `n=342` images, `3,002` instances) | **`straw_residue` mAP@50: 0.5220** (`P=0.497, R=0.565`), **Macro 4-class mAP@50: 0.1967** | Primary residue detection passes `>0.50` target; small `crop`/`other` counts pull macro average |
| **ResNet-50 U-Net Segmentation** (`segmentation_eval.json`) | `backend/data/residue_seg/test` (`204` held-out real straw & residue polygon masks, deduplicated) | **Dice: 0.9149**, **IoU: 0.8566**, Precision `0.9502`, Recall `0.8888` | Real residue benchmark (exceeds HSV `0.2682` & Otsu `0.2369` by >0.64 Dice) |
| **Spectral 31-Band GAN** (`spectral_eval.json`) | Agro-HSR `Test_1..8.mat` (`512×512×31`; `Test_7/8` strictly held out) | **RMSE: 0.0206 ± 0.0075** (`Test_7/8 = 0.0145`); `CubicSpline` 970 nm LOO MAE `0.0121` | Passes `<=0.038` on Agro-HSR foliage; senescent straw spectrometer transfer unvalidated |
| **Biochar Yield XGBoost/RF** (`biochar_yield_eval.json`) | `backend/data/lab/biochar_experiments.csv` (`1,542` lab rows, `66` feedstocks, `DOI: 10.5281/zenodo.13645157`) | **5-Fold CV R²: 0.8608** (`MAE 2.72%`), **Crop-Residue (`n=450`) R²: 0.8890**, `GroupKFold R²: 0.5680` | Real lab ML model active (`ml_predicted` + native TreeSHAP attributions) |

---

## 26. Software Testing & Quality Assurance

See [`docs/TESTING_REPORT.md`](TESTING_REPORT.md) for the final test run logs covering Python `pytest` backend suites, frontend `oxlint` static analysis, `vitest` unit/component suite, and `tsc -b && vite build` verification.

---

## 27. Deployment Architecture & DevOps

Containerized workflows (`backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`), Render Web Service blueprint (`render.yaml`), Vercel SPA headers/rewrites (`frontend/vercel.json`), and GitHub Actions CI (`.github/workflows/ci.yml`) automate lint, test, Alembic schema migration, and build checks. See [`docs/DEPLOYMENT_GUIDE.md`](DEPLOYMENT_GUIDE.md).

---

## 28. Critical Limitations, Ethical Risks & Mitigation

1. **Hyperspectral Canopy-to-Straw Domain Shift:** Agro-HSR measures live sweet-potato canopy foliage; field spectrometer cubes paired with dry agricultural straw remain needed before claiming direct field moisture calibration.
2. **Non-Residue Class Imbalance in YOLO11n:** Primary `straw_residue` detection reaches `0.5220 mAP@50`, while rare `crop`/`other` boxes in the test split limit 4-class macro mAP (`0.1967`).
3. **Cross-Feedstock Generalization Variance:** Within-distribution lab XGBoost achieves `0.8608 R²` (`0.8890` on crop residues), whereas extrapolating to unseen biomass species (`GroupKFold`) yields `0.5680 R²` due to biochemical variance.
4. **Agronomic & Carbon Caveats:** Stoichiometric nutrient mass balances and fertilizer/carbon estimates retain explicit decision-support banners to prevent unauthorized agronomic execution or false carbon-credit claims.

---

## 29. Conclusion & Future Work

AgriBiochar Intelligence delivers an integrated, documented, and testable software capstone connecting computer vision, simulation, Bayesian optimization, techno-economics, geospatial mapping, and reporting under strict scientific integrity. Next-stage laboratory partnerships should prioritize collecting multi-region labeled stubble segmentation polygons, retort proximate-analysis CSV assays for XGBoost+SHAP calibration, and GPU multi-epoch YOLO11 training.

---

## 30. References & Open-Source Attribution

1. Divya et al., *Agri-Residue-to-Resource: Smartphone-Based Spectral Reconstruction for Biochar Yield Forecasting and Crop-Residue Management*, NCET.
2. FAO / IPCC Guidelines for National Greenhouse Gas Inventories — Crop Residue-to-Product Ratios and Open Burning Emission Factors.
3. Roboflow Agriculture Waste Valorization Dataset (`CC BY 4.0`), `backend/data/roboflow/agriculture_waste`.
4. Lehmann, J., & Joseph, S. (Eds.), *Biochar for Environmental Management: Science, Technology and Implementation*, Routledge.
5. Akiba, T. et al., *Optuna: A Next-generation Hyperparameter Optimization Framework*, KDD.
6. PyTorch / Torchvision (`EfficientNet-B0`), Segmentation Models PyTorch (`ResNet-50 U-Net`), Ultralytics (`YOLO11`), FastAPI, SQLAlchemy, Alembic, React, Leaflet, Recharts, ReportLab.
