# Dev Log — Phase 10.1 Merchant Account and Tenant Model (`P10-001`)

## Key Implementation Decisions

- **Canonical Tenant vs Merchant Alignment**: Retained `tenants` (`database/models/tenant.py`) as the B2B workspace/tenant entity and added nullable `merchant_id` FK to `merchants.id` so catalog ownership (`merchant_products`, `merchant_offers`) stays cleanly separated from B2B tenant administration.
- **Non-Escalating Role Backfill**: In `0061_merchant_tenant_security.py`, existing `tenant_members.role = 'member'` values map to `VIEWER` rather than `ADMIN` or `OWNER`.
- **Widget Security Hardening**: Replaced `_ACTIVE_KEYS` / `_ACTIVE_SESSIONS` and simulated `/dev-files/t/...` responses in `backend/fashx/b2b/widget.py` with SHA-256 `TenantKey` lookup, `Tenant.status == "active"` enforcement, `TenantDomain` allowlist checks, durable `WidgetSession` persistence, and `dispatch_widget_tryon` VTO seam.
- **Verification**: `19 passed` across `tests/unit/b2b/`, `tests/security/test_tenant_isolation.py`, and `tests/security/test_b2b_flag.py`; `mypy` (`917 source files`), `ruff`, `docs_lint`, and `alembic heads` (`0061_merchant_tenant_security`) all passed.
