# Phase 10.1 Release Checklist

- [x] `database/models/tenant.py` & `database/models/merchant_audit.py` extended (`IMPLEMENTED`)
- [x] Additive migration `0061_merchant_tenant_security.py` created (`IMPLEMENTED`)
- [x] `MerchantContext`, `ROLE_PERMISSIONS`, `require_merchant_permission`, `require_platform_admin` implemented (`UNIT_TESTED`)
- [x] `MerchantTenantService`, `InvitationService`, `MembershipService`, and `record_merchant_audit` implemented (`UNIT_TESTED`)
- [x] Demo `_ACTIVE_KEYS`, `_ACTIVE_SESSIONS`, and simulated widget VTO removed from `backend/fashx/b2b/widget.py` (`UNIT_TESTED`)
- [ ] Run `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL (`PENDING`)
- [ ] Run PostgreSQL RLS & connection-pool isolation integration tests (`PENDING`)
- [ ] Wire `dispatch_widget_tryon` to production shared VTO job service (`PENDING`)
- [ ] Staging verification with synthetic Tenant A / Tenant B (`PENDING`)
