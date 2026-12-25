# Task Log — Phase 13.21: Widget Backend `offer_id`/`result_key`/EXIF Fixes & Merchant Product HTTPS Validation

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.21 uncommitted locally)
- **Status:** Local backend checks complete; `mobile/`, `static/widget/`, and `merchant-portal/` unchanged in Phase 13.21; Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Widget Session `offer_id` UUID Guard (`backend/fashx/b2b/widget.py`):**
   - Wrapped `UUID(payload.offer_id)` in `try/except ValueError` raising HTTP `422` (`INVALID_OFFER_ID`) instead of an unhandled `500`.
2. **Widget Upload Idempotency & Post-EXIF Dimensions (`backend/fashx/b2b/widget_core/upload_service.py`):**
   - Short-circuited `complete_reservation` when `reservation.status == VALIDATED` (preventing duplicate `/complete` calls after the 5-minute TTL from overwriting `VALIDATED` to `EXPIRED`), and failed fast on terminal `EXPIRED` (`410`) / `FAILED` (`422`) states.
   - Called `img.load()` before `ImageOps.exif_transpose(img) or img` and recorded **post-transpose** `width, height = transposed.size` instead of pre-rotation `img.size`.
3. **Widget Try-On Result Artifact Key Fix (`backend/fashx/b2b/widget_core/tryon_service.py`):**
   - `TryOnArtifact` defines `result_key` and `artifact_key`, not `storage_key`. Updated `get_signed_result` to prefer `artifact.result_key` -> `artifact.artifact_key` -> `artifact.storage_key` -> `job.artifact_key` so real rendered results do not return HTTP `410 RESULT_EXPIRED`.
4. **Merchant Product HTTPS `image_url` Validation (`backend/fashx/b2b/dashboard.py`):**
   - Added Pydantic `@field_validator("image_url")` on `MerchantProductPayload` enforcing `https://`, a valid hostname, and no embedded credentials.
5. **Regression Tests:**
   - Added `tests/unit/test_phase13_21_widget_backend_and_dashboard.py` (4 tests).

## Exact Verification Outputs
- **Backend static checks** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/b2b/widget.py backend/fashx/b2b/widget_core/upload_service.py backend/fashx/b2b/widget_core/tryon_service.py backend/fashx/b2b/dashboard.py tests/unit/test_phase13_21_widget_backend_and_dashboard.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 4 source files`
  - `.venv\Scripts\python.exe -m bandit -q ...`: exit `0`
- **Backend pytest (`BypassSandbox: true`):**
  - Initial combined run (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_21_widget_backend_and_dashboard.py tests/phase_10/ tests/security/test_routes_snapshot.py`): `1 failed, 7 passed, 2 warnings in 23.00s` (failure was test fixture `widget_id="w_pub"` violating `min_length=8`).
  - Re-run after updating fixture `widget_id` to `"w_public_01"` (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_21_widget_backend_and_dashboard.py`, exit `0`): `4 passed, 3 warnings in 5.96s`.

## Unverified Locally (External / Environment Blockers)
- `mobile/` (unchanged in 13.21; latest verified suite remains Phase 13.17: `49 passed, 49 total`, `287 passed, 287 total`).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live widget storefront embed, and physical Android/iOS device testing.
