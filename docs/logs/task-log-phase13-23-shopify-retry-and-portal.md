# Task Log — Phase 13.23: Shopify `Retry-After`/JSON/Backoff Cap & Merchant Portal Export/Domain Validation

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.23 uncommitted locally)
- **Status:** Local backend checks complete; `merchant-portal/` build/tests (`node_modules` absent), `mobile/`, and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Shopify `Retry-After` HTTP-Date & JSON Object Guard (`backend/fashx/commerce/shopify/client.py`):**
   - Added `_parse_retry_after()` supporting numeric seconds (clamped `>= 0`) and RFC 9110 HTTP-date headers (`email.utils.parsedate_to_datetime`), returning `None` on malformed headers instead of crashing `429` handling with `ValueError`.
   - Added `isinstance(payload, dict)` guard after `response.json()` so non-object JSON arrays raise `ShopifyAPIError("Invalid Shopify response format")`.
2. **Shopify Backoff Cap (`backend/fashx/commerce/shopify/retry.py`):**
   - Clamped `exc.retry_after` to `maximum_delay` (`min(maximum_delay, max(delay, max(0.0, exc.retry_after)))`) so large `Retry-After` headers (e.g., `3600`s) cannot stall Celery workers past their soft time limit.
3. **Merchant Portal Export & Domain Validation (`merchant-portal/src/features/exports/ExportsPage.tsx`, `integrations/IntegrationsPage.tsx`):**
   - Cleared stale `downloadUrl` when switching report type or dates, and displayed an inline alert when `latest.status !== "COMPLETED"` on `"Prepare Download Link"`.
   - Mirrored backend `validate_shop_domain` regex (`/^[a-z0-9][a-z0-9-]*\.myshopify\.com$/`) with lowercasing and trailing-dot stripping before calling `connectShopifyStore`.
4. **Regression Tests:**
   - Added `tests/unit/test_phase13_23_shopify_retry_and_client.py` (2 tests).

## Exact Verification Outputs
- **Backend static checks:**
  - `.venv\Scripts\ruff.exe check backend/fashx/commerce/shopify/client.py backend/fashx/commerce/shopify/retry.py tests/unit/test_phase13_23_shopify_retry_and_client.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 2 source files`
  - `.venv\Scripts\python.exe -m bandit -q ...`: exit `1` (1 pre-existing Low `B311` retry-jitter line at `retry.py:26`, `random.uniform` with `# noqa: S311`; `0` Medium/High).
- **Backend pytest (`BypassSandbox: true`, exit `0`, Duration: `58s`):**
  - `python -m pytest -m "not db and not frozen" tests/unit/test_phase13_23_shopify_retry_and_client.py tests/commerce/ tests/unit/catalog/test_automated_catalog_sync_and_webhooks.py tests/security/test_routes_snapshot.py`: `42 passed, 2 warnings in 51.94s`

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed on `ExportsPage.tsx` / `IntegrationsPage.tsx`.
- `mobile/` (unchanged in 13.23; latest verified suite remains Phase 13.17: `49 passed, 49 total`, `287 passed, 287 total`).
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live Shopify store, live widget storefront embed, and physical Android/iOS device testing.
