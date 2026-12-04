# Merchant Value Metric Dictionary (`12.5.v1`)

- **Registry**: `backend/fashx/pilot/merchant_value_contracts.py` (`PHASE_12_5_SOURCE_MAP`, `MerchantMetric`, `calculate_rate`).
- Maps all 15 Phase 12.5 tasks (`12.5.1`–`12.5.15`) to existing Phase 05, Phase 07, and Phase 10.5/10.6 tables and services.
- `MerchantAnalyticsService` (`backend/fashx/analytics/merchant/service.py`) explicitly enforces `transaction_data_available: False` until verified merchant order/return data is integrated.
