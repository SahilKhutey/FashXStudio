# Task Log — Phase 13.22: Export Formula/Orphan Hardening, Support Pagination Bounds, Expired Status Flush & Deep Widget Event Sanitization

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.22 uncommitted locally)
- **Status:** Local backend checks complete; `mobile/`, `static/widget/`, and `merchant-portal/` unchanged in Phase 13.22; Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **CSV Formula & Orphan Cleanup Hardening (`backend/fashx/merchant_dashboard/export_service.py`):**
   - Extended `safe_csv_cell` to also neutralize leading `\n` and whitespace-prefixed spreadsheet formulas (`text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@"))`).
   - Added best-effort storage deletion (with `logger.warning` on cleanup error) when `self.db.flush()` fails after `self.storage.put(...)` during `create_export`.
   - Flushed `record.status = ExportStatus.EXPIRED.value` before raising HTTP `410` in `get_download_url`.
2. **Expired Export Commit & Bounded Support Tickets (`backend/fashx/merchant_dashboard/router.py`, `support_service.py`):**
   - Committed the `EXPIRED` status transition in `download_dashboard_export` before re-raising HTTP `410` so expired exports do not remain `COMPLETED` in DB.
   - Added `limit: int = Query(50, ge=1, le=200)` to `list_support_tickets` and clamped `limit` (`1..200`) in `MerchantSupportService.list_tickets`.
3. **Expired Widget Session Flush (`backend/fashx/b2b/widget_core/session_service.py`):**
   - Flushed `session.status = WidgetSessionStatus.EXPIRED.value` before raising HTTP `401`.
4. **Recursive Widget Analytics Context Sanitization (`backend/fashx/b2b/widget_core/analytics_service.py`):**
   - Added `"authorization"`, `"password"`, `"secret"`, and `"cookie"` to `_FORBIDDEN_EVENT_KEYS`.
   - Made `sanitize_event_context` recurse through nested `dict` and `list` values (capped at `max_depth=4` containers and `50` list items while preserving scalar leaves).
5. **Regression Tests:**
   - Added `tests/unit/test_phase13_22_export_support_and_widget_hygiene.py` (4 tests).

## Exact Verification Outputs
- **Backend static checks** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/merchant_dashboard/export_service.py backend/fashx/merchant_dashboard/support_service.py backend/fashx/merchant_dashboard/router.py backend/fashx/b2b/widget_core/session_service.py backend/fashx/b2b/widget_core/analytics_service.py tests/unit/test_phase13_22_export_support_and_widget_hygiene.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 5 source files`
  - `.venv\Scripts\python.exe -m bandit -q ...`: exit `0`
  - Re-run after `_sanitize_value` scalar-leaf fix (`ruff` + `mypy` on `analytics_service.py`): `All checks passed!`, `Success: no issues found in 1 source file`
- **Backend pytest (`BypassSandbox: true`):**
  - Initial combined run (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_22_export_support_and_widget_hygiene.py tests/merchant_dashboard/ tests/phase_10/ tests/security/test_routes_snapshot.py`): `1 failed, 21 passed, 6 warnings in 30.18s` (caught `_sanitize_value` returning `None` for scalar leaves at `depth == 0`).
  - Re-run after fixing `_sanitize_value` (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_22_export_support_and_widget_hygiene.py`, exit `0`): `4 passed, 2 warnings in 4.67s`.

## Unverified Locally (External / Environment Blockers)
- `mobile/` (unchanged in 13.22; latest verified suite remains Phase 13.17: `49 passed, 49 total`, `287 passed, 287 total`).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live widget storefront embed, and physical Android/iOS device testing.
