# Dev Log — Phase 10.4 Commerce Integration

## Key Engineering Decisions

- **Read-Only Reference Connector (`2026-10`)**: `ShopifySettings` pins `api_version="2026-10"` and `/api/v1/merchant/commerce/shopify/connect` enforces `APPROVED_INITIAL_SCOPES` (`read_products`, `read_inventory`, `read_locations`) while rejecting write/order/customer scopes.
- **Merchant vs Brand Separation**: `map_shopify_product` maps Shopify `vendor` to `brand` (never merchant tenant) and preserves `(source_id, source_product_id)` and `source_variant_id`.
- **Webhook Security & Idempotency**: `verify_shopify_webhook` validates `X-Shopify-Hmac-Sha256` against exact raw request bytes (`hmac.compare_digest`), and `ShopifyWebhookService` deduplicates by `(integration_id, delivery_id)` while handling `app/uninstalled` by setting `DISCONNECTED`.
- **Verification**: `42 passed` across `tests/commerce/shopify/`, `tests/merchant_dashboard/`, `tests/unit/b2b/`, `tests/security/test_tenant_isolation.py`, and `tests/security/test_b2b_flag.py`; `mypy` (`947 source files`) passed; `alembic heads` verified `0064_phase10_commerce_integration (head)`.
