# Dev Log — Phase 13.12: Shopify Webhook Takedown/Scope Integrity & Widget Analytics Secret Hardening

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Taken-Down Offer Resurrection Risk (`backend/fashx/commerce/shopify/webhook_processor.py`):**
   - `inventory_levels/update` updated `MerchantOffer.status` to `"ACTIVE"` matching only `merchant_id` and `source_product_id`. An out-of-order or delayed stock event could resurrect a `DELISTED` or taken-down (`takedown_status != "NONE"`) offer. Added both conditions to the `WHERE` clause.
2. **Stale `granted_scopes` on `app/scopes_update` (`backend/fashx/commerce/shopify/webhook_processor.py`):**
   - `app/scopes_update` previously marked the delivery `PROCESSED` without updating `CommerceIntegration.granted_scopes`. Now normalizes and persists `payload["current"]` when supplied as a list.
3. **Hardcoded Production Pseudonym Key & Blank Widget Token (`backend/fashx/api/v1/merchant_analytics.py`):**
   - Replaced literal `b"fashx-widget-analytics"` with `_analytics_pseudonym_secret()`, reading `settings.auth_jwt_secret` when present and failing closed with HTTP `503` in production if absent.
   - Added `.strip()` and explicit `if not token` HTTP `401` guard so an `Authorization` header alone or whitespace-only `widget_session_token` cannot reach `resolve_session(...)`.
4. **Test Adjustment:**
   - `WidgetImpressionRequest` requires `min_length=16` on `widget_session_token` and `merchant_offer_id`; updated the test to pass a 16-space token and `merchant_offer_id=uuid4()`, exercising the `.strip()` -> 401 guard (`10 passed, 2 warnings in 8.43s`).

## Files Changed in Phase 13.12
- Modified: `backend/fashx/commerce/shopify/webhook_processor.py`, `backend/fashx/api/v1/merchant_analytics.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_12_webhook_and_analytics_security.py`, Phase 13.12 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `mobile/`, `database/`.
