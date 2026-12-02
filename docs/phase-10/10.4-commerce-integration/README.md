# Phase 10.4 — Commerce Integration

## Objective
Connect FashXStudio to merchant commerce platforms through authorized, tenant-isolated, read-only connectors.

## First Connector
Shopify Admin GraphQL API (`SHOPIFY_API_VERSION=2026-10`), reusing Phase 05 catalog acquisition and Phase 10.1/10.3 merchant tenancy.

## Architecture Rules
- Shopify store = merchant tenant; `vendor` maps to `brand`, never merchant identity.
- `(source_id, source_product_id)` and `(merchant_product_id, source_variant_id)` are canonical source identities.
- Webhooks trigger targeted refreshes; durable full-sync checkpoints govern reconciliation.
- Product removal tombstones merchant listings/variants without deleting shared `CanonicalGarment` records.

## Status
`UNIT_TESTED` locally (`STAGING_VERIFIED` and live Shopify Dev Store sandbox verification pending).
