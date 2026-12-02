# Phase 10.4 Release Checklist

- [x] Shopify selected as reference first connector (`2026-10` pinned) with read-only scope guardrails
- [x] `CommerceIntegration`, `CommerceSyncCheckpoint`, `ShopifyWebhookDelivery`, and migration `0064` implemented
- [x] `ShopifyGraphQLClient`, `execute_with_retry`, `iter_shopify_products`, `fetch_inventory_levels`, `map_shopify_product`, `ShopifyCatalogAdapter`, `ShopifyDeletionService`, `validate_merchant_url`, `verify_shopify_webhook`, and `ShopifyWebhookService` implemented and unit-tested
- [x] `/api/v1/merchant/commerce/*` and `/api/v1/webhooks/shopify/*` routers mounted in `backend/fashx/main.py`
- [ ] Configure Shopify Dev Store & app credentials in staging Secrets Manager (`PENDING`)
- [ ] Run `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL (`PENDING`)
- [ ] Execute live Shopify Dev Store end-to-end sync, update, webhook, redirect, and deletion verification (`PENDING`)
