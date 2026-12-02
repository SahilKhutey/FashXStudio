# Tenant Isolation Test Report

## Environment
- **Branch**: `feat/phase04.5-photo-upload`
- **Database**: In-memory async session doubles locally (PostgreSQL `PENDING` Docker/Postgres)
- **Migrations**: `0061_merchant_tenant_security` through `0065_phase10_merchant_analytics`
- **Test Runner**: `pytest --noconftest`

## Test Coverage

| Test ID | Scenario | Expected | Local Result |
|---|---|---|---|
| `TEN-001` | Tenant A creates/reads own workspace & analytics | Allowed | `PASS` (`test_10_6_merchant_platform_e2e.py`) |
| `TEN-002` | User A passes `X-Merchant-ID = Merchant B` | Denied (`403`) | `PASS` (`test_membership_and_permissions.py`, `test_10_6_merchant_platform_e2e.py`) |
| `TEN-003` | Widget called from unauthorized origin | Denied (`403`) | `PASS` (`test_origin_service.py`, `test_tenant_isolation.py`) |
| `TEN-004` | Widget called for suspended tenant | Denied (`403`) | `PASS` (`test_tenant_isolation.py`) |
| `TEN-005` | Cross-session VTO job lookup | Denied (`404`) | `PASS` (`test_widget_upload_and_tryon.py`) |
| `TEN-006` | Cross-tenant export UUID lookup | Denied (`404`) | `PASS` (`test_export_and_support.py`) |
| `TEN-007` | Non-admin accesses `/api/v1/platform/merchants` | Denied (`403`) | `PASS` (`test_tenant_isolation.py`) |
| `TEN-008` | Unverified `X-Merchant-ID` in `catalog/operations` | Denied (`403`) | `PASS` (`test_membership_and_permissions.py`) |
| `TEN-009` | Live Postgres RLS + pooled connection reuse | Isolated | `BLOCKED` (no local Docker/Postgres) |

## Final Result
`CONDITIONAL_PASS` locally (`UNIT_TESTED`); full PostgreSQL `INTEGRATION_TESTED` status requires CI/staging Postgres execution.
