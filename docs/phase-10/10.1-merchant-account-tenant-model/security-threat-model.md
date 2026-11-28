# Security Threat Model — Phase 10.1

| Threat | Mitigation Implemented | Residual Risk / Next Gate |
|---|---|---|
| Client spoofing `tenant_id` or `role` | `resolve_merchant_context` resolves `TenantMember` + `Tenant` + persisted permissions server-side | Postgres RLS integration test pending |
| Cross-tenant read/write via SQL bug | App-level `tenant_id` filter + `uq_tenant_products_tenant_id_id` + Postgres `FORCE ROW LEVEL SECURITY` | Live Postgres connection-pooling test pending |
| Hardcoded demo widget keys / origin spoofing | `_ACTIVE_KEYS` / `_ACTIVE_SESSIONS` removed; SHA-256 `TenantKey` lookup required; origin is supplementary only | Wire `dispatch_widget_tryon` to production VTO job engine |
| Privilege escalation via invite/role change | `ROLE_RANK` blocks assigning higher role; `LAST_OWNER_CANNOT_BE_DEMOTED`/`REVOKED`; platform endpoints require `Principal.is_admin` | Staging E2E verification pending |
| Secret leakage into audit logs | `sanitize_audit_metadata` strips token/password/api_key/secret/photo keys | Periodic log review |
