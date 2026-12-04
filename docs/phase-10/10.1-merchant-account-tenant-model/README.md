# Phase 10.1 — Merchant Account and Tenant Model (`P10-001`)

- **Objective**: Establish server-side merchant identity, multi-tenant RBAC, tenant isolation + PostgreSQL RLS, invitation & suspension lifecycles, append-only audit logging, and hardened B2B widget authentication.
- **Status**: `UNIT_TESTED` locally (`INTEGRATION_TESTED`, `STAGING_VERIFIED`, and `PRODUCTION_VERIFIED` require PostgreSQL/Docker and staging deployment).

## Deliverable Index

| Document | Scope |
|---|---|
| `README.md` | Overview and status |
| `10.1.1-tenant-schema.md` | Extended `tenants`, `tenant_keys`, `tenant_domains`, `widget_sessions`, `0061` migration |
| `10.1.2-merchant-users.md` | Multi-tenant `tenant_members` & `merchant_invitations` lifecycle |
| `10.1.3-merchant-roles.md` | `OWNER`, `ADMIN`, `CATALOG_MANAGER`, `ANALYST`, `VIEWER` + platform separation |
| `10.1.4-permissions.md` | Permission catalogue & role-permission matrix |
| `10.1.5-product-ownership.md` | Separation of `CanonicalGarment`, `MerchantProduct`, `MerchantOffer`, `TenantProduct` |
| `10.1.6-tenant-configuration.md` | `MerchantTenantConfig` schema validation & secret exclusion |
| `10.1.7-tenant-authentication.md` | `get_principal` + `resolve_merchant_context` + `TenantKey` widget auth |
| `10.1.8-rbac-implementation.md` | `MerchantContext`, `require_merchant_permission`, `require_platform_admin` |
| `10.1.9-tenant-isolation.md` | Query scoping, composite uniqueness, transaction-local Postgres RLS |
| `10.1.10-cross-tenant-security-tests.md` | Unit & security test cases |
| `10.1.11-merchant-account-creation.md` | Pending tenant creation, platform approval, owner invitation |
| `10.1.12-merchant-suspension.md` | Suspension, key/session revocation, reactivation & closure |
| `10.1.13-audit-logging.md` | `merchant_audit_events` schema, sanitization, transactional writes |
| `database-migration-report.md` | Migration `0061_merchant_tenant_security` & backfill strategy |
| `api-contracts.md` | `/api/v1/merchant/*`, `/api/v1/platform/merchants/*`, `/widget/v1/*` |
| `security-threat-model.md` | Threat model, mitigations & residual risks |
| `test-plan.md` | Unit, integration, security & RLS test plan |
| `execution-report.md` | Observed local commands, outputs & commit refs |
| `release-checklist.md` | Phase 10.1 production readiness gate |
