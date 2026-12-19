# Task Log — Phase 13.25: Release Config Credential Redaction & Merchant Overview UX Fix

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.25 uncommitted locally)
- **Status:** Local backend checks complete; `merchant-portal/` build/tests (`node_modules` absent), `mobile/`, and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Release Config Startup Error Credential Redaction (`backend/fashx/core/release_config.py`):**
   - Replaced raw `config.database_url` and `config.redis_url` interpolation in `validate_release_config` `ValueError` messages with `parsed_db.scheme or 'missing'` / `parsed_redis.scheme or 'missing'` so misconfigured startup crashes never leak embedded DB/Redis passwords into CloudWatch or Sentry logs.
2. **Merchant Portal Overview Date Window & Persistent Header (`merchant-portal/src/features/overview/DashboardPage.tsx`):**
   - Changed date-range calculation from `days` to `Math.max(0, days - 1)` so `"Today"` (`value={1}`) requests today only rather than two calendar days.
   - Kept the `<header>` and reporting-period `<select>` mounted during loading and error states instead of unmounting them on period change.
   - Confirmed `AuthProvider` (`authContext.tsx`) calls `useQueryClient()` inside `<QueryClientProvider>`, sharing the exact `QueryClient` instance created in `App.tsx`.
3. **Regression Tests:**
   - Added `tests/unit/test_phase13_25_release_config_redaction.py` (1 test).

## Exact Verification Outputs
- **Backend static checks** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/core/release_config.py tests/unit/test_phase13_25_release_config_redaction.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe backend/fashx/core/release_config.py`: `Success: no issues found in 1 source file`
  - `.venv\Scripts\python.exe -m bandit -q backend/fashx/core/release_config.py`: exit `0`
- **Backend pytest (`BypassSandbox: true`, exit `0`, Duration: `16s`):**
  - `python -m pytest -m "not db and not frozen" tests/unit/test_phase13_25_release_config_redaction.py tests/unit/test_fashn_live_provider.py tests/security/test_routes_snapshot.py`: `18 passed, 2 warnings in 12.19s`

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed on `DashboardPage.tsx`.
- `mobile/` (unchanged in 13.25; latest verified suite remains Phase 13.17: `49 passed, 49 total`, `287 passed, 287 total`).
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live Shopify store, live widget storefront embed, and physical Android/iOS device testing.
