# Phase 0 Audit — Biochar Predictor

**Audit date:** 2026-11-05  
**Scope:** Repository architecture, model/data provenance, API and frontend behavior,
deployment, security, validation, accessibility, and test/build baseline.  
**Constraint:** This phase documents findings and the implementation plan only. No
product feature code has been added as part of the audit.

## 1. Executive summary

The repository is a React/Vite frontend paired with a FastAPI/Python backend. The
frontend is deployed as a static Vercel site and the backend is deployed separately
on Render; the frontend therefore requires the Render backend URL at build/runtime
configuration time.

The application is a useful research prototype, not a validated residue-to-biochar
measurement system. Its core path combines:

- OpenCV calibration and image-quality heuristics.
- A colour-heuristic fallback, or an optional TorchScript segmentation checkpoint.
- A synthetic/heuristic RGB-to-spectrum path, or an optional spectral checkpoint.
- A deterministic empirical yield formula with Monte Carlo bounds.
- An optional Gemini advisory with deterministic fallback rules.

The repository correctly discloses many limitations in its current UI and docs, but
the current deployment and source layout make it easy to overestimate model
capability. Model checkpoints and training data are ignored, so a clean Vercel
deployment runs without those files and falls back to demo behavior. The most
urgent security issue is that `.env.example` contains a credential-shaped
`GEMINI_API_KEY` value instead of a placeholder; it must be revoked/rotated and
removed from all Git history if it is real.

## 2. Stack and repository structure

### Runtime stack

- **Frontend:** React 19, TypeScript, Vite 8, Plotly/React-Plotly, Oxlint.
- **Backend:** Python FastAPI, Pydantic, Uvicorn, OpenCV, NumPy, Pillow.
- **ML:** PyTorch/Torchvision, segmentation-models-pytorch, Ultralytics,
  HDF5/MAT support through h5py.
- **Advisory:** Google Gemini through `google-genai`, with an offline fallback.
- **Persistence:** SQLite for structured analysis logs; uploaded images are intended
  to remain request-scoped.
- **Reports:** ReportLab PDF generation.
- **Deployment:** `frontend/vercel.json` rewrites requests to the Vite SPA root.
  The FastAPI backend is deployed separately on Render. No backend Vercel function
  or CI workflow is present.

### Important folders

- [`frontend/src/`](./frontend/src/) — SPA, upload flow, results, charts, advisory,
  legal draft pages, and shared UI primitives.
- [`backend/app/`](./backend/app/) — FastAPI application, schemas, configuration,
  calibration, segmentation, spectral, yield, advisory, logging, and reports.
- [`backend/ml/`](./backend/ml/) — dataset preparation, training, evaluation, and
  detector scripts.
- [`backend/tests/`](./backend/tests/) — service, API, robustness, and split tests.
- [`docs/`](./docs/) — architecture, data card, results, and viva documentation.
- `checkpoints/`, `backend/data/`, and `runs/` — local generated data/artifacts;
  correctly ignored now, but previously committed artifacts had to be removed from
  the Git index.

## 3. API routes and request flow

The FastAPI application currently exposes:

| Route | Purpose | Current behavior |
|---|---|---|
| `GET /health` | Liveness | Returns static health/version response. |
| `GET /api/model-info` | Model metadata | Checks whether local segmentation and spectral files exist; reports `full` or `demo`. |
| `GET /api/analyses` | History | Returns recent structured SQLite logs; `limit` is not bounded by a Pydantic request model. |
| `POST /api/analyze` | Main pipeline | Validates multipart type/size, quality-checks, calibrates, segments, reconstructs spectrum, computes yield, gets advisory, saves metrics. |
| `POST /api/report` | PDF export | Accepts a complete analysis response and generates a PDF. |

`POST /api/analyze` accepts crop, area, optional stubble height, optional moisture
override, temperature, and a constrained kiln type. Server-side checks include MIME
type, 20 MB maximum size, Pydantic numeric bounds, decoded-image validity, and an
in-memory per-client rate limiter.

### Core flow

1. Read and decode JPEG/PNG into OpenCV BGR.
2. Assess brightness, sharpness, and contrast.
3. Resize to a maximum 1280-pixel longest side.
4. Detect an ID-1 reference card and warp/white-balance when present.
5. Segment residue using TorchScript if a local checkpoint exists, otherwise HSV
   colour heuristics.
6. Produce a 31-band 400–1000 nm spectrum from residue pixels.
7. Estimate moisture/LCR and compute biochar yield and offsets.
8. Request Gemini advisory when configured, otherwise use deterministic fallback.
9. Return base64 previews and save structured metrics to SQLite.

## 4. What is real ML versus deterministic or placeholder logic

### Real or potentially real ML components

- The segmentation training code can train U-Net variants and export a TorchScript
  checkpoint. However, the available CropAndWeed labels represent standing crops
  and weeds, not post-harvest residue, so this is a vegetation proxy.
- The spectral trainer can train an RGB-to-31-band generator from paired MAT/RGB
  data. The local completed sample run used only eight Agro-HSR pairs. Agro-HSR is
  sweet-potato canopy data, not residue data.
- A separate unified Ultralytics detector preparation/training path exists, but its
  detector is not wired into the main `/api/analyze` path. The earlier saved run
  used only 10% of the data and completed one epoch, with poor metrics.
- Gemini is an external generative model used only for advisory wording when an API
  key is available. It is not the image/yield model.

### Deterministic, heuristic, synthetic, or lookup behavior

- ID-1 card detection, homography, gray-world normalization, image-quality scoring,
  and the no-card fallback are OpenCV/heuristic logic.
- The residue fallback is a tan/yellow HSV mask and is explicitly demo mode.
- The spectral fallback synthesizes a crop-specific curve from mean RGB and hardcoded
  crop profiles. It is not a measured spectrum.
- Moisture and LCR are derived from heuristic band relationships or model outputs
  whose labels are synthetic/domain-shifted.
- Yield is a formula using crop bulk-density lookup, SCR, height, moisture, LCR,
  temperature and kiln factors. The P10/P50/P90 range is Monte Carlo uncertainty
  around that formula, not a calibrated confidence interval.
- Nitrogen/phosphorus offsets, carbon sequestration, and avoided-burning numbers are
  screening calculations with configurable constants, not validated agronomy or
  certified carbon accounting.
- The advisory fallback is deterministic rule/template logic.

### Model availability in a clean deployment

The runtime looks for `checkpoints/seg_resnet50.pt`, `checkpoints/spectral_gan.pt`,
and `checkpoints/mc_lcr_head.pt`. These are ignored and are not part of the GitHub
source deployment. Therefore, a clean deployment normally runs the segmentation and
spectral demo/fallback paths. `REGRESSION_MODEL_VERSION` and
`SPECTRAL_MODEL_VERSION` are still set to placeholder values.

## 5. Data sources and training status

Documented/local data sources:

- **Roboflow unified detector:** 11,273 train, 2,408 validation, and 1,566 test
  images (15,247 total), normalized into `crop`, `weed`, `straw_residue`, and
  `other`. The detector is experimental and not used by the API pipeline.
- **Agro-HSR:** local sample of eight paired RGB/MAT samples. The full public
  download is documented as approximately 8.25 GB, but the completed local
  training run used only the small sample.
- **CropAndWeed:** local labels/masks are incomplete for a production training
  pipeline. Its annotation domain is standing crops/weeds, not residue.
- **Synthetic regression data:** generated by the repository's synthetic generator;
  useful for formula self-consistency only, not physical yield validation.
- **ARAD_1K/NTIRE:** adapter exists, but no authenticated dataset was used for a
  production checkpoint. Its 400–700 nm range also does not match the app's
  400–1000 nm production configuration.

The repository's own `docs/results.md` correctly marks segmentation, spectral RMSE,
and laboratory yield validation as not evaluated. The detector's prior metrics were
approximately precision `0.007`, recall `0.181`, mAP50 `0.028`, and mAP50-95
`0.017`; those results are not an acceptable production quality gate.

## 6. Security and privacy findings

### Critical action

- [ ] `.env.example` currently contains a credential-shaped `GEMINI_API_KEY` value
  rather than a placeholder. Treat it as compromised if it is real: revoke/rotate
  the key, replace the example with `your_key_here`, and remove the secret from Git
  history if it was ever committed.
- [ ] Check the GitHub repository and all prior commits for the same key before
  deployment. Do not paste the key into issues, logs, or documentation.

### Current protections

- Root `.env` is ignored and local uploaded images are not intentionally saved.
- Upload MIME, extension/client acceptance, decoded-image, size, and numeric bounds
  checks exist.
- CORS is configurable rather than wildcard by default.
- A simple in-memory per-client rate limiter exists.
- SQLite stores analysis metrics, not image base64 previews.

### Gaps to fix

- EXIF metadata, including GPS, is not explicitly stripped before processing or
  response generation.
- In-memory rate limiting is per process and does not work consistently across
  multiple instances/restarts.
- SQLite history has no user/field ownership model and `/api/analyses` is not
  authenticated; it is unsafe as a shared multi-user history endpoint.
- The report endpoint trusts a complete client-supplied analysis object rather than
  generating/revalidating values server-side.
- Third-party Gemini data processing needs explicit opt-in/privacy messaging and a
  configurable disable path.
- No security headers, request correlation IDs, abuse monitoring, or dependency
  vulnerability scan is configured.

## 7. Validation, dependency, and documentation findings

- `backend/requirements.txt` lists package names without pinned versions or a lock
  file. This makes builds non-reproducible.
- The backend test suite contains service, API, robustness, and split tests. Current
  source inventory shows roughly 43 test functions/methods.
- Baseline backend collection currently fails in the active environment because the
  installed FastAPI version imports `opentelemetry`, which is not listed/installed
  by `requirements.txt`. This is a dependency/environment reproducibility failure,
  not a passing test result.
- Frontend production build passes.
- Frontend Oxlint passes with an existing `react(set-state-in-effect)` warning in
  `AnalyzePage.tsx`.
- No GitHub Actions workflow exists.
- Frontend has no component-test setup. Backend has no tests for the requested
  carbon, emissions, image metadata stripping, rate-limit boundaries, or new field
  input semantics.
- README and docs exist and are unusually candid about domain shift, but several
  values are repeated across README, config, docs, and UI. They need a single
  assumptions/data-provenance source.
- Legal pages are explicitly drafts with unresolved retention, contact, logging, and
  legal-jurisdiction placeholders.

## 8. Accessibility and UX findings

### Strengths

- The existing flow has labeled form fields, keyboard focus styles, image `alt`
  text in the viewer, `role="alert"`/`role="status"` in several states, mobile
  camera capture, and responsive CSS.
- The app visibly labels many values as estimated/simulated.

### Problems

- The current home experience is an analysis form rather than a first-time farmer
  flow. It presents crop cards, calibration terminology, spectral terminology, and
  many parameters before the first result.
- The upload zone is a `div` with `role="button"` rather than a native button/input
  pattern; keyboard handling is incomplete and nested buttons can create event
  conflicts.
- Tablist controls in `ImageViewer` do not expose `role="tab"`/`aria-selected` or
  tab-panel relationships.
- Charts and visual gauges do not consistently expose a text summary for screen
  readers. Information is still often communicated through color plus small labels.
- Emoji are used as primary visual cues and may not be meaningful in all locales.
- Language support is English-only; the current font stack does not deliberately
  guarantee Kannada/Hindi/Telugu coverage.
- No dark mode, installable PWA manifest/service worker, offline state, or low-bandwidth
  queue exists.
- Plotly is loaded in the main bundle; the production build reports a multi-megabyte
  chunk, which is a significant low-end Android/slow-3G risk.
- The first screen does not provide the requested “Take photo” primary action,
  language choice, onboarding, or “My fields” entry point.
- Privacy and model limitations exist, but are not presented at the most relevant
  capture/result decision points in farmer-friendly language.

## 9. Vercel/Render deployment assessment

- Vercel currently serves the frontend Vite output only.
- `frontend/vercel.json` rewrites all paths to `/`, which supports an SPA fallback
  but does not proxy `/api/*` to FastAPI.
- The API base URL is selected from `VITE_API_URL`, then `VITE_BACKEND_URL`, then
  localhost. Since the backend is deployed on Render, the production Vercel project
  must use the Render service URL through `VITE_API_URL` or `VITE_BACKEND_URL`.
- Render deployment configuration is not represented by a repository-level
  `render.yaml` or documented service manifest, so deployment settings, health
  checks, start command, region, scaling, and environment variables cannot be
  audited from source alone.
- Ignored model/data artifacts are not available in a clean Vercel checkout. The
  Render backend must use separately provisioned model artifacts, a lightweight
  client model, or an explicit demo mode.
- A Python ML backend with Torch, OpenCV, Ultralytics, and ReportLab should not be
  moved into a Vercel function; keeping it on Render avoids that specific Vercel
  function size/cold-start constraint.

## 10. Proposed implementation plan

The existing stack will be retained. The major architectural change will be a
lightweight application shell/state flow in React plus a small, centralized
assumptions/calculations module in Python. Heavy Plotly/model work will be lazy
loaded or moved behind an explicit backend boundary rather than bundled into the
first mobile screen.

### Commit/validation boundaries

1. **Phase 0 — audit and hygiene**
   - Add this audit, `TODO_DATA.md`, and a corrected `.env.example`.
   - Rotate/remove any exposed credential before further deployment.
   - Add pinned backend dependency strategy and GitHub Actions baseline.
   - Run backend tests, frontend lint, and frontend build.
2. **Phase 1 — honest core calculations and privacy**
   - Centralize assumptions and range/confidence models.
   - Add input schemas for moisture category, scale/reference choice, density,
     temperature, kiln, area units, and validation/coaching results.
   - Strip EXIF by default, harden report validation, bound history queries, and
     document storage/third-party behavior.
   - Add calculation/API tests before changing the UI.
3. **Phase 2 — carbon, burn comparison, soil advice, and history/report**
   - Implement visible editable assumptions in one config source.
   - Add indicative carbon/income and burning comparisons.
   - Add soil/pH/next-crop advice and local-first field/season history.
   - Keep all claims explicitly estimated and non-certified.
4. **Phase 3 — farmer-first UI redesign**
   - Introduce language selection, locale files, short onboarding, large capture
     action, three optional questions, plain-language result hierarchy, accessible
     accordions, confidence/disclaimer panels, and listen support.
   - Add Noto Sans fallback/font strategy and dark mode.
5. **Phase 4 — offline/PWA and explainability**
   - Add manifest/service worker, offline indicator, IndexedDB queue, compressed
     uploads, and a lightweight on-device fallback only if validated.
   - Add an explainability overlay that is clearly described as model attention/
     heuristic evidence, not causal proof.
6. **Phase 5 — active learning and directory**
   - Add consented actual-yield feedback, personal accuracy metrics/export, retrain/
     evaluate tooling, and the static moderated kiln/buyer directory.
   - Add deployment and data-retention review before enabling shared submissions.

### Explicitly deferred until data exists

No implementation should claim “perfect” prediction, certified carbon credits,
laboratory spectral measurement, or agronomic prescription. Verified residue masks,
field yield measurements, carbon methodology coefficients, emissions factors, local
soil guidance, directory records, and translations must be supplied or approved
before their corresponding feature is promoted beyond an indicative prototype.
