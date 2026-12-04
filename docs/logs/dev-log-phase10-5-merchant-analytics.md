# Dev Log — Phase 10.5 Merchant Analytics

## Key Engineering Decisions

- **Tenant-Scoped Event Ledger**: Created `merchant_analytics_events` with `(tenant_id, event_id)` uniqueness (`uq_merchant_analytics_tenant_event`) and `merchant_analytics_daily` with `Date` (`metric_date`), keeping platform-wide `domain_events` separate.
- **Strict Property Allowlists & Pseudonyms**: `validate_event_properties` rejects unknown or prohibited PII/secret keys (`photo_url`, `measurements`, `access_token`, `email`) rather than silently dropping them; `make_session_pseudonym` computes keyed HMAC-SHA256 `(tenant_id, session_id)`.
- **No Sales or Returns-Reduction Claims**: `MerchantAnalyticsService` sets `transaction_data_available: false` and `safe_rate` returns `None` when denominators are zero.
- **Verification**: `48 passed` across Phase 10 tests, `mypy` (`957 source files`) passed, and `alembic heads` verified `0065_phase10_merchant_analytics (head)`.
