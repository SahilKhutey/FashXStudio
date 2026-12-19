# Task Log — Phase 13.9: Fail-Closed Identity Hardening, Search Error Hygiene & Merchant Tenant Cache Isolation

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.9 uncommitted locally)
- **Status:** Local backend unit/security checks complete; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Shared Fail-Closed UUID Helper (`backend/fashx/security/deps.py`):**
   - Added `parse_principal_uuid(principal: Principal) -> UUID`, raising `unauthorized("Authenticated identity has an invalid user ID")` (`ApiError` 401) instead of letting malformed external IDs trigger HTTP 500 `ValueError`.
2. **Hardened Shopper & Account Endpoints:**
   - `backend/fashx/api/v1/me.py`: replaced raw `UUID(principal.user_id)` with `parse_principal_uuid(principal)` on `get_me`, `get_my_consents`, `update_my_consent_alias`, and `delete_me`.
   - `backend/fashx/commerce_wardrobe/router.py`: replaced raw `UUID(principal.user_id)` with `parse_principal_uuid(principal)` on `save_to_wardrobe`, `list_my_wardrobe`, `remove_from_wardrobe`, `remove_from_user_wardrobe`, `create_buy_click`, and `submit_tryon_feedback`.
3. **Search Identity & Error-Leak Hygiene (`backend/fashx/catalog/search/router.py`):**
   - Replaced raw `UUID(principal.user_id)` with `parse_principal_uuid(principal)` (when `principal and principal.user_id`) on `search_products`, `semantic_search`, `visual_search`, and `record_search_event`.
   - Narrowed `except Exception as exc: raise HTTPException(400, detail=str(exc))` on `semantic_search` and `visual_search` to `except ValueError` so unexpected database/internal failures are not leaked to clients as HTTP 400.
4. **Merchant Portal Multi-Tenant Cache Isolation (`merchant-portal/src/auth/authContext.tsx`):**
   - Cleared `setActiveMerchant(null)` and `queryClient.clear()` on `logout`, `handleUnloaded`, and `handleExpired` so switching merchant accounts or expiring a session cannot leak cached tenant queries or `X-Merchant-ID` headers.
5. **Regression Test (`tests/unit/test_phase13_9_principal_uuid_and_search_errors.py`):**
   - Verifies `parse_principal_uuid`, 401 fail-closed responses across `me.py`, `commerce_wardrobe/router.py`, and `catalog/search/router.py`, and non-masking of unexpected `RuntimeError` in `semantic_search` and `visual_search`.

## Exact Verification Outputs
- **Backend lint, typecheck & security scan** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/security/deps.py backend/fashx/api/v1/me.py backend/fashx/commerce_wardrobe/router.py backend/fashx/catalog/search/router.py tests/unit/test_phase13_9_principal_uuid_and_search_errors.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe backend/fashx/security/deps.py backend/fashx/api/v1/me.py backend/fashx/commerce_wardrobe/router.py backend/fashx/catalog/search/router.py tests/unit/test_phase13_9_principal_uuid_and_search_errors.py`: `Success: no issues found in 5 source files`
  - `.venv\Scripts\python.exe -m bandit -q backend/fashx/security/deps.py backend/fashx/api/v1/me.py backend/fashx/commerce_wardrobe/router.py backend/fashx/catalog/search/router.py`: exit `0`
- **Backend pytest** (exit `0`, `BypassSandbox: true`):
  - `python -m pytest -m "not frozen" tests/unit/test_phase13_9_principal_uuid_and_search_errors.py tests/security/test_b2b_flag.py`: `7 passed, 2 warnings in 20.27s`
  - Earlier combined run (`task-2534`) also showed `test_routes_snapshot.py` (`test_openapi_routes_match_snapshot` and `test_global_app_routes_match_snapshot_no_leak`) and `test_phase13_7_feed_pagination_and_tryon_flag.py` passing (`8 passed` before fixing `query_image_asset_id` in the new test).
- `mobile/` and `database/` were not modified in Phase 13.9.

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
