# API Documentation — AgriBiochar Intelligence

Base URL (Local): `http://localhost:8000`  
Interactive Swagger UI: `/docs` · OpenAPI Schema: `/openapi.json`

---

## 1. System & Telemetry

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Liveness check returning `{"status": "ok", "version": "0.1.0"}` |
| `GET` | `/api/model-info` | Public | Returns segmentation/spectral/regression model versions, run mode, and honest evidence flags |
| `GET` | `/api/research/metrics` | Public | Reads real evaluation JSON files (`classifier_eval.json`, `detector_eval.json`, `segmentation_eval.json`, `biochar_yield_eval.json`) |
| `GET` | `/api/admin/overview` | `Bearer JWT (admin)` | Returns live table counts (`users`, `analyses`, `fields`, `simulations`, `optimizations`, `quality_records`), user list, checkpoint flags, and audit entries |

---

## 2. Authentication & Account Management (`/api/auth`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/auth/register` | Public | Register `farmer`, `researcher`, or `admin` (`bcrypt` hash + JWT token) |
| `POST` | `/api/auth/login` | Public | OAuth2 password form login |
| `POST` | `/api/auth/login-json` | Public | JSON `{email, password}` login for SPA clients |
| `GET` | `/api/auth/me` | `Bearer JWT` | Fetch authenticated user profile |
| `PATCH` | `/api/auth/profile` | `Bearer JWT` | Update `name`, `organization`, `region` |
| `POST` | `/api/auth/change-password` | `Bearer JWT` | Verify current password & persist updated bcrypt hash |

---

## 3. Core Pipeline & Computer Vision

| Method | Path | Body / Params | Response Summary |
|---|---|---|---|
| `POST` | `/api/analyze` | Multipart `image`, `crop` (`wheat\|rice\|maize\|sugarcane\|rice_husk\|unknown`), `area_m2`, `stubble_height`, `moisture_override`, `pyrolysis_temperature_c`, `kiln_type`, `soil_type`, `next_crop` | Full 5-stage analysis (`calibration`, `image_quality`, optional `classification` + `detections`, `segmentation`, 31-band `spectral`, `pyrolysis` with P10/P50/P90 & avoided burning, `advisory`, transient base64 overlays, saves numeric log) |
| `POST` | `/api/classify` | Multipart `image`, optional `confidence_threshold` (default `0.45`) | EfficientNet-B0 class prediction (`rice_straw`, `wheat_straw`, `maize_stover`, `sugarcane_trash`, `rice_husk`, `other_residue`), confidence, top-3 alternatives, `unknown` rejection when `< threshold` |
| `POST` | `/api/detect` | Multipart `image`, `conf` | YOLO11n bounding boxes (`[x1, y1, x2, y2]` normalized) + `instance_count` |
| `POST` | `/api/segment` | Multipart `image` | Segmentation SCR, binary mask + overlay base64, elapsed ms, coverage caveat |

---

## 4. Predictive Modeling, Optimization & Quality

| Method | Path | Request Fields | Response Summary |
|---|---|---|---|
| `POST` | `/api/predict-biochar` | `feedstock_type`, `dry_mass_kg`, `moisture_pct`, `temperature_c`, `residence_time_min`, `heating_rate_c_min`, optional `ash_pct`, `fixed_carbon_pct`, etc. | Yield %, biochar kg, uncertainty bounds, `source_type` (`ml_predicted` or `mathematical_estimate`), `feature_attributions`, domain warnings |
| `POST` | `/api/simulate` | `name`, `feedstock_type`, `feedstock_kg`, `moisture_pct`, `temperature_c`, `residence_time_min`, `heating_rate_c_min`, `kiln_type`, `save_scenario` | Compares 350 / 500 / 650 °C + custom scenario, 300–800 °C sweep curve, saves to DB if requested |
| `GET` | `/api/simulations` | Optional Bearer JWT | Lists recent saved simulation scenarios |
| `POST` | `/api/optimize` | `feedstock_type`, `feedstock_kg`, `moisture_pct`, `kiln_type`, `objective`, `n_trials`, `max_temp_c` | Optuna TPE recommended Temp / Time / Rate, expected yield & cost vs `500 °C / 60 min` baseline, trial history |
| `POST` | `/api/quality/estimate` | `feedstock_type`, `temperature_c` | Screening properties (pH, EC, ash, FC, total C, N/P/K, BET area) explicitly tagged `mathematical_estimate` |
| `POST` | `/api/quality/lab` | Feedstock, temp + measured properties (`ph`, `ash_pct`, etc.) | Stores row explicitly tagged `laboratory_measured` |
| `GET` | `/api/quality` | — | Lists stored quality assessments |

---

## 5. Domain Calculators, Map, History, Chat & Exports

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/biomass` | Public | FAO/IPCC RPR biomass, dry mass, collectable mass, GJ energy, biochar potential & ±20% spread |
| `POST` | `/api/economics` | Public | Kiln CapEx/OpEx, processing/energy/packaging costs, `break_even_price_inr_per_kg`, Conservative/Expected/Optimistic scenarios |
| `POST` | `/api/carbon-impact` | Public | Sequestered CO2e, pyrolysis process CO2e, net carbon removal, open-burning PM2.5 (g) & BC (g) savings |
| `GET/POST` | `/api/fields` | Optional JWT | List or create field coordinates (`latitude`, `longitude`, `area_ha`) & crop RPR biomass |
| `DELETE` | `/api/fields/{field_id}` | Optional/Owner | Delete registered field |
| `GET` | `/api/fields/regional-summary` | Public | Aggregate mapped area & biomass across crops |
| `GET` | `/api/analyses` | Public | Legacy list of recent `analysis_logs` |
| `GET` | `/api/analyses/paginated` | Public | Filterable, paginated history response (`?page=1&per_page=20&crop=...`) |
| `DELETE` | `/api/analyses/{analysis_id}` | Optional JWT | Delete an analysis log entry |
| `GET` | `/api/dashboard-stats` | Public | Aggregated KPI counts & crop/kiln breakdowns |
| `POST` | `/api/chat` | Public | RAG-grounded AI / offline fallback advisor returning `response` & Markdown `citations` |
| `POST` | `/api/report` | Public | Generate vector PDF report (`application/pdf`) from `AnalysisResponse` |
| `GET` | `/api/reports/csv` | Public | Stream `analysis_logs` as downloadable CSV |
