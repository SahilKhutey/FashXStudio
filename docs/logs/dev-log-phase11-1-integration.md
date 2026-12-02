# Dev Log — Phase 11.1 Integration Testing Architecture

## Summary

Completed `P11-001-001` baseline mapping and implemented the Phase 11.1 integration test architecture, shared staging/CI configuration guardrails, `.github/workflows/phase-11-integration.yml`, and the `docs/phase-11/11.1-integration-testing/` pack.

## Engineering Notes

- **Reusing Real Repository Boundaries:** Rather than introducing duplicate test models or mock services, `tests/phase_11/` imports and exercises existing FashXStudio domain contracts (`MerchantTenantService`, `CatalogAuthorizationEvaluator`, `map_shopify_product`, `SafeImageFetcher`, `ImagePermissionService`, `validate_fabric_claim`, `FakeEmbedder`, `validate_vector_invariants`, `validate_image`, `compute_request_hash`, `validate_provider_output`, `validate_merchant_url`, `insert_merchant_event`, `MerchantAnalyticsService`, `ErasureTombstone`, and `create_app`).
- **Environment Safety Guard:** `tests/phase_11/config.py` validates `FASHX_ENV in {"test", "staging"}` and rejects any `TEST_DATABASE_URL` containing production-like identifiers (`prod`, `production`, `live`), while keeping `@pytest.mark.provider_live` strictly gated behind `ALLOW_LIVE_VTO_TESTS=true` and `FASHX_ENV=staging`.
- **Honest Local vs. Staging Separation:** All staging-dependent checks (PostgreSQL `pgvector`, Redis, private S3, Cognito, Shopify Dev Store, and live billable VTO provider runs) are explicitly recorded as `NOT RUN` / `BLOCKED` in `11.1.26-test-execution-report.md` and `11.1-final-acceptance.md`.
