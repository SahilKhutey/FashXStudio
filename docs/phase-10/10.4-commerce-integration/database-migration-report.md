# Database Migration Report (`0064_phase10_commerce_integration`)

- **Previous Head**: `0063_phase10_merchant_dashboard`
- **New Head**: `0064_phase10_commerce_integration`
- **Tables Created**:
  - `commerce_integrations` (unique `(merchant_id, provider, shop_domain)`, status check constraint)
  - `commerce_sync_checkpoints` (durable cursor/bulk-op/counts)
  - `shopify_webhook_deliveries` (unique `(integration_id, delivery_id)`, status check constraint)
- **Verification**: `alembic heads` verified locally (`0064_phase10_commerce_integration (head)`). Live Postgres `upgrade`/`downgrade`/`check` is `PENDING`.
