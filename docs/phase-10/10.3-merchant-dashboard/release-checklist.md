# Phase 10.3 Release Checklist

- [x] `get_current_merchant_id()` in `catalog/operations/router.py` fixed to verify `MerchantMembership`
- [x] `MerchantMembership`, `MerchantAnalyticsAttribution`, `MerchantTryOnUsage`, `MerchantExport`, `MerchantSupportTicket` + `TryOnJob.merchant_id`/`merchant_offer_id` added in migration `0063`
- [x] `backend/fashx/merchant_dashboard/` reporting, export, support, and RBAC services implemented and mounted
- [x] `merchant-portal/` React + TypeScript + OIDC PKCE application scaffolded
- [ ] Run `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL (`PENDING`)
- [ ] Run `merchant-portal` `npm ci && npm run typecheck && npm run build` (`PENDING` dependency install approval)
- [ ] Execute staging cross-tenant isolation tests against PostgreSQL (`PENDING`)
