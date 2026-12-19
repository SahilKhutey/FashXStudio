# Task Log — Phase 13.14: App Boot Resilience, Root Gate Controls & Async JWKS Health Readiness

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.14 uncommitted locally)
- **Status:** Local mobile and backend checks complete; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Mobile Root Boot Resilience & Gate Controls (`mobile/app/_layout.tsx`):**
   - Wrapped `supabase.auth.getSession()` and `onAuthStateChange` handling in `try/catch/finally` so storage/auth failures on cold boot clear `setIsLoading(false)` instead of leaving shoppers stuck on the loading spinner.
   - Wired `onPress` on the forced-update gate button to open the App Store (iOS) or Play Store (Android) with inline error fallback if `Linking.openURL` fails (previously the button had no `onPress` handler).
   - Added a `Retry` button (`common.retry`) to the maintenance gate calling `loadRemoteConfig()` so shoppers can re-check without force-closing the app.
   - Removed unused `session` destructuring from `useAuthStore()`.
2. **Non-Blocking Cached JWKS Readiness Check (`backend/fashx/health/router.py`):**
   - Cached `jwt.PyJWKClient` per `auth_jwks_url` via `@lru_cache(maxsize=4)` (`cache_keys=True`) instead of recreating the client on every `/health/ready` probe.
   - Ran `client.get_signing_keys` via `asyncio.to_thread(...)` so synchronous HTTP fetches do not block FastAPI's asyncio event loop.
3. **Regression Tests:**
   - Added `mobile/__tests__/phase13_14_root_gates.test.tsx` (3 tests: cold-boot `getSession` rejection clears loading, maintenance gate retry clears gate, forced-update button invokes `Linking.openURL`).
   - Added `tests/unit/test_phase13_14_health_jwks_async.py` (1 test: client cache reuse + local/missing-URL/error handling).

## Exact Verification Outputs
- **Mobile typecheck, lint & full Jest** (`cd mobile; npx tsc --noEmit; npx eslint . --max-warnings 0; npx jest --ci --runInBand`, exit `0`, Duration: `52s`):
  - `Test Suites: 46 passed, 46 total`
  - `Tests:       281 passed, 281 total`
  - `Time:        33.568 s`
- **Mobile Android bundle** (`npx expo export --platform android`, exit `0`, Duration: `28s`):
  - `Android Bundled 17452ms node_modules\expo-router\entry.js (1676 modules)`
  - `_expo/static/js/android/entry-aba4ce0b989a3fdf167bb39121ceb80b.hbc (4.9MB)`
- **Backend lint, typecheck & security scan** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/health/router.py tests/unit/test_phase13_14_health_jwks_async.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 2 source files`
  - `.venv\Scripts\python.exe -m bandit -q backend/fashx/health/router.py`: exit `0`
- **Backend pytest** (exit `0`, `BypassSandbox: true`):
  - `python -m pytest -m "not db and not frozen" tests/unit/test_phase13_14_health_jwks_async.py tests/security/test_routes_snapshot.py`: `3 passed, 2 warnings in 10.49s`

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
