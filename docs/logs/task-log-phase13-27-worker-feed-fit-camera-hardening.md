# Task Log — Phase 13.27: Worker Adapter Cleanup, Job State Guards, Feed Honesty, Fit Basis & Camera/Portal Hardening

- **Date:** 2026-12-19
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.27 uncommitted locally)
- **Status:** Local backend and mobile checks complete; `merchant-portal/src/api/client.ts` edited but unbuilt locally (`node_modules` and `package-lock.json` absent); Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Worker Adapter Lifecycle (`backend/fashx/workers/app.py`):**
   - Wrapped `ProcessTryOnJobUseCase.execute` in `try ... finally` inside `run_tryon_job` to invoke `adapter.close()` (awaiting if awaitable) and log warnings on close errors, preventing per-task `httpx.Client` connection-pool leaks on live `FashnApiAdapter` runs.
2. **Try-On Job Terminal & Submit Error Guards (`backend/fashx/tryon/application/process_job.py`):**
   - Returned early without overwriting status or re-submitting when `job.status in ("cancelled", "failed", "submission_unknown")`, preventing double-billing on re-delivered `submission_unknown` jobs.
   - Re-raised non-retryable `TryOnError` instances from `adapter.submit()` (`provider_auth`, `provider_credits`, `bad_input`) so they mark the provider attempt `FAILED` and fail the job accurately instead of stranding it in `submission_unknown`. Kept retryable `TryOnError` and unexpected exceptions in `submission_unknown`.
3. **Feed Personalization Honesty & Offer Selection (`backend/fashx/recommendation/application/generate_feed.py`, `backend/fashx/recommendation/ranker.py`):**
   - Removed the fabricated `if active_photo: undertone = "warm"` assumption and its now-unused `get_active_photo` query; `undertone` remains `"neutral"` until a calibrated undertone is persisted.
   - Replaced blind `offers[0]` selection with `max(offers, key=_offer_sort_key)` preferring in-stock, most recently synced/checked offers.
   - Guarded `PersonalizedRanker.rank_and_diversify` against `top_k <= 0` (returning `[]`) and clamped `diversity_lambda` to `[0.0, 1.0]`.
4. **Fit Service Precision & Basis Handling (`backend/fashx/fit/service.py`):**
   - Replaced truthiness `or` fallbacks for `minimum_cm`/`maximum_cm` in `_size_ranges_from_chart` with explicit `is not None` checks so an explicit `0` bound is not masked by `min_cm`/`max_cm`.
   - In `FitRecommendationService.recommend`, returned `INSUFFICIENT_DATA` (`CHEST_MEASUREMENT_REQUIRED`) when `chest_cm` is `None` instead of subtracting `0`, normalized `product.available_sizes` case-insensitively, and targeted `Decimal("0.0")` ease on `BODY`-basis charts (`Decimal("6.0")` on `GARMENT`-basis charts).
5. **Mobile CameraCapture Feedback (`mobile/src/features/tryon/CameraCapture.tsx`):**
   - Added rejection handling and visible `permissionErrorText` for `Linking.openSettings()` and `requestPermission()` in the non-`GRANTED` permission state.
   - Set `captureError` when `takePictureAsync()` resolves without `photo?.uri` instead of failing silently.
6. **Merchant Portal API Client (`merchant-portal/src/api/client.ts`):**
   - Stripped trailing slashes from `API_BASE`, normalized leading `/` on `path`, and guarded `errObj.code`/`errObj.request_id` behind object checks.
7. **Regression Tests:**
   - Added `tests/unit/test_phase13_27_worker_feed_fit_hardening.py` (10 tests).
   - Added `mobile/__tests__/phase13_27_camera_capture.test.tsx` (3 tests).

## Exact Verification Outputs
- **Backend static checks** (sandbox, exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/workers/app.py backend/fashx/tryon/application/process_job.py backend/fashx/recommendation/application/generate_feed.py backend/fashx/recommendation/ranker.py backend/fashx/fit/service.py tests/unit/test_phase13_27_worker_feed_fit_hardening.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe backend/fashx/workers/app.py backend/fashx/tryon/application/process_job.py backend/fashx/recommendation/application/generate_feed.py backend/fashx/recommendation/ranker.py backend/fashx/fit/service.py`: `Success: no issues found in 5 source files`
  - `.venv\Scripts\python.exe -m bandit -q -ll ...`: exit `0`
- **Backend pytest (`BypassSandbox: true`, exit `0`):**
  - Initial combined run (`task-3529`, exit `1`): `1 failed, 36 passed, 2 warnings in 38.09s` (`test_size_ranges_from_chart_preserves_zero_min_bound` raised Pydantic `ValidationError: Input should be greater than 0` on `minimum_cm=Decimal('0')`, confirming `is not None` prevents masking); updated test to assert `ValidationError`.
  - `python -m pytest tests/unit/test_phase13_27_worker_feed_fit_hardening.py -q` (`task-3544`, exit `0`): `10 passed, 2 warnings in 9.38s`
  - `python -m pytest tests/integration/test_rc07_personalized_feed.py tests/unit/test_mvp3_discovery_personalization.py tests/security/test_routes_snapshot.py -m "not db and not frozen" -q` (`task-3558`, exit `0`): `7 passed, 2 warnings in 13.33s`
- **Mobile checks (sandbox, exit `0`):**
  - `npx tsc --noEmit` and `npx eslint . --max-warnings 0` (`task-3530`): exit `0`
  - `npx jest __tests__/phase13_27_camera_capture.test.tsx --runInBand` (`task-3550`): `Test Suites: 1 passed, 1 total`, `Tests: 3 passed, 3 total`, `Time: 3.307 s`
  - `npx jest --runInBand` (`task-3557`): `Test Suites: 50 passed, 50 total`, `Tests: 290 passed, 290 total`, `Time: 35.729 s`

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed for the `client.ts` edit.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- Android `expo export` was not re-run in Phase 13.27 (last run in Phase 13.17: `1676 modules`, `4.9MB` HBC).
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live Shopify store, live widget storefront embed, and physical Android/iOS device testing.
