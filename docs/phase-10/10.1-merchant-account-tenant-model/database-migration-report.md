# Database Migration Report (`0061_merchant_tenant_security`)

- **Previous Head**: `0060_add_feedback_loop_tables`
- **New Head**: `0061_merchant_tenant_security` (`database/migrations/versions/0061_merchant_tenant_security.py`)
- **Tables Created**: `merchant_roles`, `merchant_permissions`, `merchant_role_permissions`, `merchant_invitations`, `merchant_audit_events`
- **Tables Extended**: `tenants`, `tenant_keys`, `tenant_products` (`uq_tenant_products_tenant_id_id`), `tenant_members` (`role_id`, `status`, `revoked_at`, `revoked_by`, `updated_at`), `widget_sessions` (`key_id`, `tryon_count`, `revoked_at`)
- **Role Backfill**: Maps existing `tenant_members.role` (`OWNER` -> `OWNER`, `ADMIN` -> `ADMIN`, `CATALOG_MANAGER` -> `CATALOG_MANAGER`, `ANALYST` -> `ANALYST`, `member`/other -> `VIEWER`, never auto-escalating `member` to admin).
- **PostgreSQL RLS**: Enables & forces RLS with `USING` + `WITH CHECK` on `tenant_domains`, `tenant_keys`, `tenant_products`, `widget_sessions`, `tenant_usage`, and `merchant_invitations` when executing on PostgreSQL.
- **Verification Status**: `alembic heads` verified locally (`0061_merchant_tenant_security (head)`). Live `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL is `PENDING` (no local Docker/Postgres).
