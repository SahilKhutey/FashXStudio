# Task Log — Phase 10.1 Merchant Account and Tenant Model (`P10-001`)

- **Branch**: `feat/phase04.5-photo-upload`
- **Status**: `UNIT_TESTED` locally

## Completed Tasks

1. Audited existing `database/models/tenant.py`, `database/models/catalog.py` (`Merchant`), `database/models/catalog_operations.py`, `backend/fashx/b2b/widget.py`, `backend/fashx/b2b/dashboard.py`, `backend/fashx/security/deps.py`, and migration `0025_b2b_multi_tenant` / `0060_add_feedback_loop_tables`.
2. Extended `database/models/tenant.py`, created `database/models/merchant_audit.py`, updated `database/models/__init__.py`, and added migration `0061_merchant_tenant_security.py` with seeded roles/permissions, `tenant_members.role_id` safe backfill, and PostgreSQL RLS policies.
3. Implemented `backend/fashx/b2b/auth/` (`permissions.py`, `context.py`, `tenant_resolver.py`, `dependencies.py`), `backend/fashx/b2b/audit/service.py`, `backend/fashx/b2b/tenants/` (`config.py`, `lifecycle.py`, `service.py`, `router.py`), and `backend/fashx/b2b/members/` (`invitations.py`, `service.py`), and mounted `/api/v1/merchant/*` and `/api/v1/platform/merchants/*` in `backend/fashx/main.py`.
4. Hardened `backend/fashx/b2b/widget.py` and `backend/fashx/b2b/dashboard.py` by removing hardcoded `_ACTIVE_KEYS`, `_ACTIVE_SESSIONS`, origin-only fallback, and simulated try-on responses.
5. Added unit & security tests in `tests/unit/b2b/` and `tests/security/test_tenant_isolation.py`, plus the 20-document Phase 10.1 documentation pack under `docs/phase-10/10.1-merchant-account-tenant-model/`.
