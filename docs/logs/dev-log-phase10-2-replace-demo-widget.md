# Dev Log — Phase 10.2 Replace the Demo Widget (`P10-002`)

## Key Engineering Decisions

- **Package Isolation (`widget_core` vs `widget.py`)**: Placed modular widget services under `backend/fashx/b2b/widget_core/` so `backend/fashx/b2b/widget.py` remains the clean router entry point without Python module/package name collision.
- **No Raw Tokens or Base64 Photos**: `WidgetSessionService` returns `wses_...` once and stores only its SHA-256 `token_hash`; `WidgetUploadService` issues private storage keys + signed PUT URLs (`S3Storage.create_upload_url`) and strips EXIF/GPS metadata on `/complete`.
- **Honest Fit & Visual Simulation Disclosure**: Removed hardcoded `fit_score: 0.94`; `WidgetTryOnService` returns `INSUFFICIENT_DATA` (`fit_guaranteed=False`) when validated fit data is unavailable alongside the required AI visual simulation disclosure and short-lived `signed_get_url`.
- **Verification**: `26 passed` in B2B + widget unit/security suites, `docs lint ok`, `ruff check .` passed, `mypy` (`924 source files`) passed, and `alembic heads` verified `0062_widget_production_integration (head)`.
