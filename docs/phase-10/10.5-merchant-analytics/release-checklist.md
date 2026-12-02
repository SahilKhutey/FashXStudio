# Phase 10.5 Release Checklist

- [x] Canonical 7-event taxonomy (`MerchantEventName`) and strict property allowlist (`validate_event_properties`) implemented
- [x] `MerchantAnalyticsEvent`, `MerchantAnalyticsDaily` (`Date`), and migration `0065` with Postgres RLS created
- [x] Atomic deduplication (`insert_merchant_event`), idempotent rollup (`recompute_daily_aggregate`), and outbox worker (`process_merchant_analytics_outbox`) implemented
- [x] `/api/v1/merchant/analytics/*` reporting and ingestion routes mounted with `ANALYTICS_READ` / `WidgetSessionService` auth
- [x] Zero sales/returns-reduction claims (`transaction_data_available: false`, `None` on zero denominator)
- [ ] Run `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL (`PENDING`)
- [ ] Execute PostgreSQL concurrency deduplication & RLS isolation integration tests (`PENDING`)
