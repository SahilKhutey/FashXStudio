# Task Log — Phase 13.19: Retention Wardrobe Cascade Guard, EXIF `None` Crash Fix & Zero Backend `B110` Sweep

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.19 uncommitted locally)
- **Status:** Local backend checks complete; `mobile/` and `merchant-portal/` unchanged in Phase 13.19; Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Retention Saved-Wardrobe Cascade Guard & Metric Fix (`backend/fashx/application/retention.py`):**
   - Tightened `cleanup_unsaved_tryons` to filter at the **job** level (`AND NOT EXISTS (SELECT 1 FROM tryon_artifacts sa JOIN wardrobe_items wi ON wi.tryon_artifact_id = sa.id WHERE sa.job_id = j.id)`) so deleting an unsaved artifact's parent `tryon_job` cannot cascade-delete a sibling artifact saved in `wardrobe_items`.
   - Deduplicated `job_ids` and `storage_keys` with `dict.fromkeys(...)` and incremented `storage_keys_purged` only when `storage.delete` is actually present and invoked.
2. **EXIF `None` Crash Fix (`backend/fashx/profile/images/prepare_photo.py`):**
   - Guarded `ImageOps.exif_transpose(img)` against returning `None` (which previously set `img = None` before `img.mode`) and replaced the silent catch with `logger.warning(...)`.
3. **Final 5 Backend Silent Catches Cleared (Zero `B110` Across `backend/fashx/`):**
   - `backend/fashx/gateway/middleware.py`: logged warning when maintenance flag check fails.
   - `backend/fashx/catalog/embeddings/preprocessing.py`: logged warning on EXIF transpose failure.
   - `backend/fashx/catalog/enrichment/orchestrator.py`: logged warning on AI fallback text extraction failure.
   - `backend/fashx/catalog/images/pipeline.py`: logged warning on storage compensation cleanup failure.
   - `backend/fashx/media/validation.py`: logged warning on EXIF normalization failure.
4. **Regression Tests:**
   - Added `tests/unit/test_phase13_19_retention_and_b110_cleanup.py` (2 tests).

## Exact Verification Outputs
- **Backend static checks & repo-wide Bandit `B110` sweep** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/application/retention.py backend/fashx/profile/images/prepare_photo.py backend/fashx/gateway/middleware.py backend/fashx/catalog/embeddings/preprocessing.py backend/fashx/catalog/enrichment/orchestrator.py backend/fashx/catalog/images/pipeline.py backend/fashx/media/validation.py`: `All checks passed!`
  - `.venv\Scripts\ruff.exe check tests/unit/test_phase13_19_retention_and_b110_cleanup.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 7 source files`
  - `.venv\Scripts\python.exe -m bandit -q -t B110 -r backend/fashx`: exit `0` (Duration: `18s`, zero `B110` issues remaining across `backend/fashx/`).
- **Backend pytest** (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_19_retention_and_b110_cleanup.py tests/unit/test_retention.py tests/unit/test_mvp6_privacy_reliability_deployment.py tests/security/test_routes_snapshot.py`, `BypassSandbox: true`, exit `0`, Duration: `22s`):
  - `18 passed, 2 warnings in 17.82s`

## Unverified Locally (External / Environment Blockers)
- `mobile/`: unchanged in Phase 13.19 (latest verified suite remains Phase 13.17: `49 passed, 49 total` / `287 passed, 287 total`).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
