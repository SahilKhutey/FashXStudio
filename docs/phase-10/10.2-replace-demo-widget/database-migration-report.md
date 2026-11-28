# Database Migration Report (`0062_widget_production_integration`)

- **Previous Head**: `0061_merchant_tenant_security`
- **New Head**: `0062_widget_production_integration`
- **Tables Created**: `widget_configs`, `widget_uploads`, `widget_events`
- **Tables Extended**: `widget_sessions` (`widget_config_id`, `token_hash`, `merchant_product_id`, `merchant_offer_id`, `origin_domain`, `consent_policy_version`, `consent_granted_at`, `widget_version`, `tryon_job_id`, `last_activity_at`)
- **RLS**: Enables and forces PostgreSQL Row-Level Security on `widget_configs`, `widget_uploads`, and `widget_events`.
- **Verification**: `alembic heads` verified (`0062_widget_production_integration (head)`). Live Postgres `upgrade`/`downgrade`/`check` is `PENDING`.
