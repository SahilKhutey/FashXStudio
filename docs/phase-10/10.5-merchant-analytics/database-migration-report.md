# Storage & Migration Report (`0065_phase10_merchant_analytics`)

- **Previous Head**: `0064_phase10_commerce_integration`
- **New Head**: `0065_phase10_merchant_analytics`
- **Tables Created**:
  - `merchant_analytics_events` (`uq_merchant_analytics_tenant_event`, `ck_merchant_analytics_schema_version`, `ck_merchant_analytics_event_name`)
  - `merchant_analytics_daily` (`metric_date` as `DATE`, `uq_merchant_analytics_daily_dimension`)
- **RLS**: `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` on both tables when running on PostgreSQL.
