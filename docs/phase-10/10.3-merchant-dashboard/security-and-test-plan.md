# Phase 10.3 Security Review & Test Plan

- **Cross-Tenant Isolation**: `resolve_merchant_context` and `get_current_merchant_id` verify `MerchantMembership` (`ACTIVE`) on every request; `MerchantExportService.get_export` scopes by `merchant_id` (404 on cross-tenant UUID).
- **Formula Injection**: `safe_csv_cell` neutralizes `=`, `+`, `-`, `@`, `\t`, `\r`.
- **Test Suites**:
  - `tests/merchant_dashboard/test_membership_and_permissions.py`
  - `tests/merchant_dashboard/test_reporting_and_date_filters.py`
  - `tests/merchant_dashboard/test_export_and_support.py`
- **Pending**: Live PostgreSQL integration suite (`alembic upgrade head; downgrade -1; upgrade head; alembic check`) and `merchant-portal` `npm install && npm run build` (not run due to no local Docker/Postgres and `AGENTS.md` Rule 7).
