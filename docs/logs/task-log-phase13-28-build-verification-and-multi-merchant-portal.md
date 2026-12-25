# Task Log — Phase 13.28: Full Build Verification, OpenAPI Drift Fix, Multi-Merchant Portal & AWS Validator Fix

- **Date:** 2026-12-24
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `a621807` (Phases 13.6–13.27 committed locally; Phase 13.28 uncommitted locally)
- **Status:** Full local build verification executed across backend, mobile (Android & iOS bundles), storefront widgets, and `merchant-portal/`; Postgres/Redis/Docker, `pip-audit` upgrades, `merchant-portal` lockfile/ESLint, and live external gates remain blocked/unverified.

## Scope Completed
1. **OpenAPI TypeScript Schema Drift Fixed (`mobile/src/api/schema.d.ts`):**
   - Running the CI `api-types` check detected 1 drift (`list_support_tickets_api_v1_merchant_dashboard_support_get` missing `limit?: number;` from Phase 13.22).
   - Updated and regenerated `mobile/src/api/schema.d.ts` via `openapi-typescript 7.13.0` after adding the memberships endpoint (`openapi_ts=0 mobile_tsc=0`).
2. **Multi-Merchant Workspace Discovery & Switching (`backend/fashx/merchant_dashboard/router.py`, `schemas.py`, `tests/security/routes.snapshot.txt`, `merchant-portal/src/api/memberships.ts`, `merchant-portal/src/api/client.ts`, `merchant-portal/src/components/PortalLayout.tsx`, `merchant-portal/src/styles.css`):**
   - Added `GET /api/v1/merchant/dashboard/memberships` using `parse_principal_uuid` (fail-closed `401`) and active `MerchantMembership` joined to `Merchant` (`display_name or name`).
   - Added `getMemberships()`, `getActiveMerchant()`, and `sessionStorage`-backed `setActiveMerchant()` (cleared on logout/expiry/unload via existing `authContext.tsx` calls).
   - Updated `PortalLayout.tsx` with loading/error/empty (`No merchant workspace assigned`) states, single-merchant auto-selection, multi-merchant `<select aria-label="Active merchant">` switcher with cross-tenant query cache removal (`queryKey[0] !== "merchant-memberships"`), operator email display, and `logout()` error handling.
   - Added `tests/unit/test_phase13_28_merchant_memberships.py` (3 tests).
3. **Merchant Portal Production Safety & Tests (`merchant-portal/.env.example`, `src/api/client.ts`, `src/auth/oidc.ts`, `src/auth/authContext.tsx`, `src/App.tsx`, `src/styles.css`, `src/api/client.test.ts`, `src/auth/oidc.test.ts`):**
   - Added `merchant-portal/.env.example` documenting all 5 `VITE_*` variables.
   - Enforced HTTPS/no-credentials URL guards (allowing `localhost`/`127.0.0.1`/`[::1]` HTTP) in `resolveApiBaseUrl()` and `assertSafeOidcUrl()`.
   - Added `PortalErrorBoundary`, smart `QueryClient` retry (skip `400/401/403/404/422`), and `try/catch` around `createOidcUserManager()` in `AuthProvider`.
   - Added 6 Vitest unit tests (`client.test.ts`, `oidc.test.ts`).
4. **AWS Environment Validator Fix (`infra/aws/scripts/validate_environment.sh`):**
   - Replaced `aws s3api head-bucket ... || echo 'OK'` (which masked failures as `OK`) with explicit `OK` / `MISSING_OR_DENIED` / `NOT_FOUND` checks and non-zero exit (`FAILED=1`) when any required resource is missing.

## Exact Verification Outputs
- **Static & Security Checks:**
  - `.venv\Scripts\ruff.exe check .`: `All checks passed!` (exit `0`)
  - `.venv\Scripts\mypy.exe .`: `Success: no issues found in 1916 source files` (exit `0`)
  - `.venv\Scripts\python.exe -m bandit -r backend/fashx -ll -ii -q`: exit `0`
  - `python -m alembic heads`: `0065_phase10_merchant_analytics (head)` (exit `0`)
  - `.venv\Scripts\python.exe -m pip_audit --desc on` (**exit `1`**): `Found 33 known vulnerabilities in 3 packages` (`dnspython 2.9.0` fix `2.9.2`, `filelock 4.2.4` fix `4.3.0`, `pytest 8.4.2` fix `9.0.3`; not modified without approval)
- **Backend Pytest Suites (`BypassSandbox: true`):**
  - `python -m pytest tests/unit/test_phase13_28_merchant_memberships.py -q`: `3 passed, 2 warnings in 4.14s` (exit `0`)
  - `task-3824` (`test_routes_snapshot.py` subset): both route snapshot tests passed (`..`); initial `test_phase13_28_merchant_memberships.py` failed on `Principal(email=...)` and `HTTPException` vs `ApiError`, fixed and re-passed above
  - `python -m pytest tests -q -p no:cacheprovider -m "integration and not db and not frozen"` (`task-3747`): `339 passed, 4 skipped, 3036 deselected, 1 xfailed, 4 warnings in 341.12s (0:05:41)` (exit `0`)
  - `python -m pytest tests --ignore=tests/unit -q -p no:cacheprovider -m "not db and not frozen and not integration"` (`task-3762`): `2 failed, 792 passed, 9 skipped, 625 deselected, 7 warnings in 644.89s (0:10:44)` (the 2 failures were `test_routes_snapshot.py` reading updated `routes.snapshot.txt` against a process imported before `GET /api/v1/merchant/dashboard/memberships` was added; both passed fresh in `task-3824`)
  - `python -m pytest tests/unit -q -p no:cacheprovider -m "not db and not frozen and not integration"` (`task-3846`): `1954 passed, 1 deselected, 6 warnings in 1146.06s (0:19:06)` (exit `0`)
- **Mobile Builds & Checks:**
  - `openapi-typescript` + `npx tsc --noEmit` (`task-3822`): `openapi_ts=0 mobile_tsc=0`
  - `npx eslint . --max-warnings 0`: `mobile_eslint=0`
  - `npx expo-doctor` (`task-3636`): `21/21 checks passed. No issues detected!`
  - `npx jest --runInBand` (`task-3759`): `Test Suites: 50 passed, 50 total`, `Tests: 290 passed, 290 total`, `Time: 61.827 s` (exit `0`)
  - `npx expo export --platform android` (`task-3615`): `1676 modules`, `4.9MB` HBC (exit `0`)
  - `npx expo export --platform ios` (`task-3625`): `1582 modules`, `4.7MB` HBC (exit `0`)
- **Storefront Widgets:**
  - `node --check static/widget/fashx-widget.js` and `static/widget/v2/fashx-widget.js`: `widget_v1=0 widget_v2=0`
- **Merchant Portal (`npm install --package-lock=false --no-audit --no-fund`, `added 111 packages in 34s`):**
  - `npx tsc --noEmit`, `npx vitest run`, `npx vite build` (`task-3820`): `Test Files  2 passed (2)`, `Tests  6 passed (6)`, `105 modules transformed`, `334.16 kB` JS (`103.29 kB` gzip), `built in 1.21s`, `tsc=0 vitest=0 build=0`
  - Earlier `npx tsc -b` exited `0` (generated `merchant-portal/tsconfig.tsbuildinfo`, deleted)

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: no `package-lock.json` committed, `eslint` is referenced by `npm run lint` but missing from `devDependencies`, and `.github/workflows/ci.yml` has no `merchant-portal` job.
- `infra/aws/scripts/validate_environment.sh`: `bash` not on PATH (`bash=MISSING`), so syntax check was not executed locally.
- `pip-audit`: 3 vulnerable packages remain until dependency upgrade approval (`dnspython`, `filelock`, `pytest`).
- `docker`, `psql`, `pg_isready`, `redis-server`, `java`, `adb` absent locally; `-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`, Docker image build, and native Android/iOS builds were not run.
- `gh auth status`: not logged in. Live AWS staging, Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live Shopify store, live widget embed, and physical Android/iOS device testing remain pending.
