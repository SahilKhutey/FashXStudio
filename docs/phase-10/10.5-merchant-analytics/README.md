# Phase 10.5 — Merchant Analytics

## Objective
Provide merchants with accurate, tenant-isolated analytics for widget impressions, product detail views, virtual try-on starts, completions, failures, merchant redirects, and permitted product saves.

## Architecture
Business event -> transactional outbox / validated endpoint -> `merchant_analytics_events` -> idempotent `merchant_analytics_daily` rollup -> reporting API (`/api/v1/merchant/analytics/*`) -> merchant dashboard.

## Non-Negotiable Controls
- Tenant identity resolved server-side via `require_merchant_permission(MerchantPermission.ANALYTICS_READ)` or active `WidgetSessionService`.
- Event IDs deduplicated atomically via `(tenant_id, event_id)`.
- Prohibited PII/secret properties rejected in `policy.py`.
- Redirects are not purchases; no sales or returns-reduction claims (`transaction_data_available: false`).

## Status
`UNIT_TESTED` locally (`INTEGRATION_TESTED` against PostgreSQL RLS and staging E2E pending).
