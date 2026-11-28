# Phase 10.3 API Contracts & Database Design

## Endpoints (`/api/v1/merchant/dashboard/*`)
- `GET /overview` (`dashboard:view`)
- `GET /catalog` (`catalog:view`)
- `GET /ingestion` (`ingestion:view`)
- `GET /images` (`catalog:view`)
- `GET /vto` (`analytics:view`)
- `GET /engagement` (`analytics:view`)
- `GET /usage` (`usage:view`)
- `POST /exports`, `GET /exports/{export_id}`, `GET /exports/{export_id}/download` (`analytics:export`)
- `GET /integrations` (`integrations:view`)
- `POST /support`, `GET /support` (`support:create`)

## Migration `0063_phase10_merchant_dashboard`
- Adds `merchant_memberships`, `merchant_analytics_attribution`, `merchant_tryon_usage`, `merchant_exports`, `merchant_support_tickets`.
- Extends `tryon_jobs` with `merchant_id` and `merchant_offer_id` + reporting indexes.
