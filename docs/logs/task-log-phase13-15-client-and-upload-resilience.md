# Task Log — Phase 13.15: API AbortSignal Forwarding & Photo Upload Resilience

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.15 uncommitted locally)
- **Status:** Local mobile checks complete; `backend/` unchanged in this phase; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Caller `AbortSignal` Forwarding (`mobile/src/api/client.ts`):**
   - Forwarded caller-supplied `init.signal` aborts into the internal `AbortController` used by `requestOnce` (handling already-aborted signals immediately and removing the `"abort"` listener in `finally`).
   - Ensures TanStack Query cancellations and unmounted-screen requests actually abort underlying `fetch` calls instead of running until the 20s internal timeout.
2. **Photo Upload Resilience & Structured Errors (`mobile/src/lib/upload.ts`):**
   - Added `UploadError extends Error` carrying `status`, `code`, `reject_reason`, and `reason`, plus `toUploadError(status, body)` so non-JSON gateway responses (e.g. HTML 502) and structured backend envelopes always throw real `Error` instances with clear messages.
   - Stripped trailing slashes from `env.apiUrl` (`env.apiUrl.replace(/\/+$/, "")`) and applied `encodeURIComponent(userId)` to `/api/v1/profile/{userId}/photos`.
   - Added `x.timeout = 45_000`, `x.ontimeout` (`code: "upload_timeout"`), `x.onabort` (`code: "upload_aborted"`), and wrapped `x.onerror` in `UploadError` (`code: "network_error"`).
   - Replaced raw `throw retry.body?.error || retry.body` and `throw first.body?.error || first.body` with `toUploadError(...)`.
3. **Regression Tests:**
   - Added `mobile/__tests__/phase13_15_client_and_upload_resilience.test.ts` (2 tests: caller `AbortSignal` forwarding in `api()`; trailing-slash URL normalization + `encodeURIComponent`, timeout `UploadError`, and non-JSON HTML 502 `UploadError`).

## Exact Verification Outputs
- **Mobile typecheck, lint & full Jest** (`cd mobile; npx tsc --noEmit; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; npx eslint . --max-warnings 0; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; npx jest --ci --runInBand`, exit `0`, Duration: `47s`):
  - `Test Suites: 47 passed, 47 total`
  - `Tests:       283 passed, 283 total`
  - `Snapshots:   0 total`
  - `Time:        30.907 s`
- **Mobile Android bundle** (`npx expo export --platform android --output-dir ...`, `EXPO_NO_TELEMETRY=1`, `BypassSandbox: true`, exit `0`, Duration: `21s`):
  - `Android Bundled 13668ms node_modules\expo-router\entry.js (1676 modules)`
  - `_expo/static/js/android/entry-6ff9a2de849d9dc6961ee749e0be2bfe.hbc (4.9MB)`

## Unverified Locally (External / Environment Blockers)
- `backend/`: unchanged in Phase 13.15 (latest backend verification remains Phase 13.13/13.14).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
