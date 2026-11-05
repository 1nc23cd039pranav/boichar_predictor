# Changelog

## Unreleased

### Phase 1/2 hardening
- Added explicit estimate ranges, confidence reasons, out-of-distribution warnings,
  carbon income, process-emission, PM2.5, black-carbon and soil-dose fields.
- Added optional residue density, carbon price, soil type and soil pH inputs.
- Removed the credential-shaped example Gemini value from `.env.example`.
- Added a privacy/calculation disclosure path and centralized data-verification queue.

### Delivery
- Added a minimal installable PWA shell with cache-first static assets.
- Added GitHub Actions for backend tests and frontend lint/build.

The spectral and impact outputs remain indicative until the datasets and coefficients
listed in `TODO_DATA.md` are replaced and independently validated.
