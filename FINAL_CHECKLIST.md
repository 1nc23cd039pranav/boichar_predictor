# Implementation checklist

## Done
- Mobile camera/gallery capture and responsive single-page analysis flow.
- Server-side JPEG/PNG and size validation, rate limiting, SQLite logging and privacy notice.
- Yield low/central/high ranges, confidence level/reasons and image-quality/OOD warning.
- Optional density, temperature, kiln, carbon price, soil and pH inputs.
- Indicative carbon income, CO2e, PM2.5 and black-carbon screening outputs.
- Calculation disclosure panel, voice read-out, PWA manifest/service worker shell.
- `TODO_DATA.md`, `AUDIT.md`, `CHANGELOG.md`, `.env.example` cleanup and GitHub Actions CI.
- Backend: 38 tests passing. Frontend: production build passing.

## Partial
- Offline support currently caches the app shell; analysis still needs a backend connection.
- History is available through the SQLite API, but a farmer-facing field/season history screen is not complete.
- Spectral reconstruction and residue segmentation remain estimates and require field validation.
- Soil advice uses documented placeholder multipliers pending verified trials.
- Language selection, full Kannada/Hindi/Telugu translation, onboarding and directory UI are not complete.

## Deferred
- On-device TensorFlow.js/ONNX inference and IndexedDB sync queue.
- Calibrated explainability heatmap and a validated OOD classifier.
- Consent-based actual-yield feedback, retraining export and metrics dashboard.
- Moderated kiln/buyer directory and map.
- PDF/report history enhancements and full component-test suite.

These deferred items are intentionally not represented as complete features. Replace the
assumptions listed in `TODO_DATA.md` before using results for agronomy or carbon credits.
