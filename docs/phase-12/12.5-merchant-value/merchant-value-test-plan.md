# Merchant Value Test Plan (`MVAL-001`–`MVAL-028`)

- **Local Audit Suite**: `tests/phase_12/test_12_5_merchant_value_audit.py`
- **Coverage**: `MVAL-023` zero-denominator `None` guard (`calculate_rate`), numerator bounds validation, `MVAL-024` evidence classification separation, `PHASE_12_5_SOURCE_MAP` completeness, and `MerchantAnalyticsService.safe_rate` / `MerchantEventRecord` contract alignment.
- **Staging / Postgres Pending**: Live sync reconciliation (`MVAL-004`, `MVAL-005`), widget P95 load telemetry (`MVAL-009`), and cross-tenant isolation (`MVAL-025`) against real pilot merchant data remain `PENDING`.
