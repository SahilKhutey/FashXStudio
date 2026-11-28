# Dev Log — Phase 10.3 Merchant Dashboard

## Key Engineering Decisions

- **Closed `X-Merchant-ID` Header Bypass**: Replaced `get_current_merchant_id()` in `backend/fashx/catalog/operations/router.py` with async `MerchantMembership` validation against `principal.user_id` (allowing explicit `principal.is_admin` selection for platform admins).
- **Honest Nullable Metrics**: `MerchantReportingService` returns `None` (`"Unavailable"` in `DashboardPage.tsx`) when `impressions == 0` (`product_ctr`), no completed VTO jobs exist (`average_completion_seconds`, `p50_completion_seconds`, `p95_completion_seconds`), or no `MerchantTryOnUsage` rows exist (`allocation_status="UNAVAILABLE"`).
- **Attribution Windowing**: `get_engagement_summary()` filters on `MerchantAnalyticsAttribution.created_at` joined with `DomainEvent` rather than assuming `DomainEvent.created_at`.
- **Formula-Safe Exports**: `safe_csv_cell()` prefixes `=`, `+`, `-`, `@`, `\t`, `\r` with `'` across all CSV output cells.
- **Verification**: `34 passed` across `tests/merchant_dashboard/`, `tests/unit/b2b/`, `tests/security/test_tenant_isolation.py`, and `tests/security/test_b2b_flag.py`; `docs lint ok`, `ruff check .` passed, `mypy` (`933 source files`) passed, and `alembic heads` verified `0063_phase10_merchant_dashboard (head)`.
