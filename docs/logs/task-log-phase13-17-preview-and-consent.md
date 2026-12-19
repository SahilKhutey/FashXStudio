# Task Log — Phase 13.17: PhotoPreview Error Display, Consent Screen Error/Config Recovery & EXIF Normalization Logging

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.17 uncommitted locally)
- **Status:** Local mobile and backend checks complete; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Visible Errors in Try-On `PhotoPreview` (`mobile/src/features/tryon/components/PhotoPreview.tsx`, `mobile/app/tryon/capture.tsx`, `mobile/src/features/tryon/errors.ts`):**
   - Added optional `error?: string | null` prop and `accessibilityRole="alert"` banner to `PhotoPreview` so upload/try-on errors are shown immediately while reviewing the selected photo (previously `capture.tsx` called `setError(...)` in `"preview"` mode without passing it to `PhotoPreview`, causing silent failure).
   - Cleared stale `error` on `onRetake`, wired `UploadError` message preservation in `capture.tsx`, and added `upload_timeout`, `upload_aborted`, `network_error`, `upload_rate_limited`, `concurrent_uploads_exceeded`, and `media_storage_quota_exceeded` messages to `mapTryOnErrorCode`.
2. **Onboarding Consent Screen Bug & Recovery Fixes (`mobile/app/onboarding/consent.tsx`):**
   - Fixed `t(errorKey(grant.error))` (was passing an `Error` object into `errorKey`, producing `"errors.[object Object]"`) by extracting string `code` and rendering `getErrorMessage(errCode)`.
   - Surfaced `/config` fetch failures (`isError: isConfigError`, `refetch: refetchConfig`) with an alert box and `"Try again"` button so shoppers are not stuck with a silently disabled `Continue` button.
   - Replaced `cfg!.consent_version` non-null assertion with an explicit runtime guard and handled `WebBrowser.openBrowserAsync(...)` rejections with an inline alert.
3. **EXIF Normalization Silent Catch Cleanup (`backend/fashx/tryon/validation/image_inspector.py`):**
   - Replaced the last Bandit `B110` (`except Exception: pass` on `ImageOps.exif_transpose`) across `tryon`, `workers`, `commerce`, `account`, and `fit` with `logger.warning("Failed to apply EXIF orientation normalization: %s", exc)`.
4. **Regression Tests:**
   - Added `mobile/__tests__/phase13_17_preview_and_consent.test.tsx` (2 tests).
   - Added `tests/unit/test_phase13_17_image_inspector_exif.py` (1 test).

## Exact Verification Outputs
- **Mobile full Jest suite** (`cd mobile; npx jest --ci --runInBand`, exit `0`, Duration: `41s`):
  - `Test Suites: 49 passed, 49 total`
  - `Tests:       287 passed, 287 total`
  - `Snapshots:   0 total`
  - `Time:        35.459 s, estimated 42 s`
- **Mobile Android Hermes bundle** (`cd mobile; $env:EXPO_NO_TELEMETRY='1'; npx expo export --platform android --output-dir ...`, `BypassSandbox: true`, exit `0`, Duration: `30s`):
  - `Android Bundled 16762ms node_modules\expo-router\entry.js (1676 modules)`
  - `_expo/static/js/android/entry-56ec4c17913a6f87afbe4eb006135011.hbc (4.9MB)`
- **Backend static checks & Bandit B110 sweep** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/tryon/validation/image_inspector.py tests/unit/test_phase13_17_image_inspector_exif.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe backend/fashx/tryon/validation/image_inspector.py`: `Success: no issues found in 1 source file`
  - `.venv\Scripts\python.exe -m bandit -q -t B110 -r backend/fashx/tryon backend/fashx/workers backend/fashx/commerce backend/fashx/account backend/fashx/fit`: exit `0`
- **Backend pytest** (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_17_image_inspector_exif.py`, `BypassSandbox: true`, exit `0`):
  - `1 passed, 2 warnings in 3.71s`

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
