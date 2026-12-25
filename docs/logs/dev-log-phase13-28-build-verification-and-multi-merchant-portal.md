# Dev Log — Phase 13.28: Full Build Verification, OpenAPI Drift Fix, Multi-Merchant Portal & AWS Validator Fix

- **Date:** 2026-12-24
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Key Findings During Full Build Verification:**
  1. `openapi-typescript` drift check caught `list_support_tickets_api_v1_merchant_dashboard_support_get` missing `limit?: number;` (from Phase 13.22).
  2. `merchant-portal/` lacked `.env.example`, production HTTPS URL guards, `ErrorBoundary`, smart React Query retry, and any way for multi-merchant operators to discover/select `X-Merchant-ID` (backend returned `400 MERCHANT_SELECTOR_REQUIRED` for >1 active membership). It also lacks `package-lock.json`, `eslint` in `devDependencies`, and a CI job.
  3. `infra/aws/scripts/validate_environment.sh` masked failed `s3api head-bucket` calls with `|| echo 'OK'` and exited `0` even when required AWS resources were missing.
  4. `pip-audit --desc on` exited `1` with `33 known vulnerabilities in 3 packages` (`dnspython 2.9.0`, `filelock 4.2.4`, `pytest 8.4.2`). Not changed without approval per `AGENTS.md`.
- **Changes Made:**
  - Added `GET /api/v1/merchant/dashboard/memberships` (`router.py`, `schemas.py`), updated `routes.snapshot.txt`, regenerated `mobile/src/api/schema.d.ts`, and added `tests/unit/test_phase13_28_merchant_memberships.py`.
  - Added `merchant-portal/.env.example`, `src/api/memberships.ts`, `src/api/client.test.ts`, `src/auth/oidc.test.ts`; added HTTPS/no-credentials guards, `sessionStorage`-persisted active merchant selector with cross-tenant cache flush, `PortalErrorBoundary`, smart `QueryClient` retry, `try/catch` around `createOidcUserManager()`, operator email display, and logout error handling.
  - Hardened `infra/aws/scripts/validate_environment.sh` to report truthful statuses and exit `1` on missing/unhealthy resources.
- **Issues Hit & Resolved:**
  - Initial `test_phase13_28_merchant_memberships.py` used `Principal(email=...)` and `HTTPException`; updated to `Principal(user_id=..., subject=..., roles=frozenset())` and `fashx.security.errors.ApiError` (`3 passed, 2 warnings in 4.14s`).
  - `npx tsc -b` emitted untracked `merchant-portal/tsconfig.tsbuildinfo`, which was deleted.
  - `task-3762` imported `fashx.main` before the new memberships endpoint was added, causing stale-process failures on `test_routes_snapshot.py` only; both snapshot tests passed fresh in `task-3824`.
- **Verification Summary:**
  - Backend: `ruff check .` (`All checks passed!`), `mypy .` (`Success: no issues found in 1916 source files`), `bandit -r backend/fashx -ll -ii -q` (exit `0`), `alembic heads` (`0065_phase10_merchant_analytics (head)`), `integration` non-DB (`339 passed, 4 skipped, 1 xfailed`), non-unit feature/security (`792 passed, 9 skipped`, 2 stale-import snapshot failures verified green in `task-3824`), `tests/unit` (`1954 passed, 1 deselected`).
  - Mobile: `openapi_ts=0`, `tsc=0`, `eslint=0`, `expo-doctor` (`21/21 checks passed`), `jest` (`50 passed, 50 total` / `290 passed, 290 total`), Android export (`1676 modules`, `4.9MB` HBC), iOS export (`1582 modules`, `4.7MB` HBC).
  - Widgets: `widget_v1=0 widget_v2=0`.
  - Merchant Portal (`npm install --package-lock=false`): `tsc=0 vitest=0 build=0` (`2 passed / 6 tests`, `105 modules`, `334.16 kB` JS / `103.29 kB` gzip).
