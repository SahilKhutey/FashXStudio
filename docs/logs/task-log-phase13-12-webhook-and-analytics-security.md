# Task Log — Phase 13.12: Shopify Webhook Takedown/Scope Integrity & Widget Analytics Secret Hardening

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.12 uncommitted locally)
- **Status:** Local backend unit, analytics, lint, typecheck, and bandit checks complete; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Prevent Inventory Webhooks from Resurrecting Taken-Down Offers (`backend/fashx/commerce/shopify/webhook_processor.py`):**
   - Added `MerchantOffer.takedown_status == "NONE"` and `MerchantOffer.status != "DELISTED"` to the `inventory_levels/update` `UPDATE` query so delayed/out-of-order stock webhooks can never flip a deleted or legally taken-down offer back to `ACTIVE`.
2. **Persist Shopify Scope Changes (`backend/fashx/commerce/shopify/webhook_processor.py`):**
   - On `app/scopes_update`, normalized and persisted `payload["current"]` into `CommerceIntegration.granted_scopes` when a list of scope strings is supplied.
3. **Widget Analytics Pseudonym Secret & Token Hardening (`backend/fashx/api/v1/merchant_analytics.py`):**
   - Added `_analytics_pseudonym_secret()` using `settings.auth_jwt_secret` when configured, failing closed with HTTP `503` (`ANALYTICS_PSEUDONYM_SECRET_NOT_CONFIGURED`) in `settings.is_production` if missing, and keeping `b"fashx-widget-analytics"` strictly as a non-production dev/test fallback.
   - Stripped and checked `token = (widget_session_header or payload.widget_session_token or "").strip()`, raising HTTP `401` (`Widget session token required`) for missing or whitespace-only widget session tokens.
4. **Regression Test (`tests/unit/test_phase13_12_webhook_and_analytics_security.py`):**
   - Verifies `inventory_levels/update` SQL includes `takedown_status` and `status !=` / `status <>` guards, `app/scopes_update` normalizes & saves `granted_scopes`, `_analytics_pseudonym_secret()` prod/dev behavior, and `ingest_widget_impression` rejects whitespace-only tokens with HTTP 401.

## Exact Verification Outputs
- **Backend lint, typecheck & security scan** (exit `0`):
  - Initial pass (`ruff`, `mypy`, `bandit` on `webhook_processor.py`, `merchant_analytics.py`, and test): `All checks passed!`, `Success: no issues found in 3 source files`, `bandit` exit `0`.
  - Post-`.strip()` pass (`merchant_analytics.py` and test): `All checks passed!`, `Success: no issues found in 2 source files`, `bandit` exit `0`.
- **Backend pytest** (exit `0`, `BypassSandbox: true`):
  - `python -m pytest -m "not frozen" tests/unit/test_phase13_12_webhook_and_analytics_security.py tests/analytics/merchant`: `10 passed, 2 warnings in 8.43s`
  - Earlier run (`task-2705`) also confirmed `tests/security/test_routes_snapshot.py` passed (`test_openapi_routes_match_snapshot` and `test_global_app_routes_match_snapshot_no_leak`).
- `mobile/` and `database/` were not modified in Phase 13.12.

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
