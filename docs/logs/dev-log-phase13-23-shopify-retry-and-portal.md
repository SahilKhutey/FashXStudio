# Dev Log — Phase 13.23: Shopify `Retry-After`/JSON/Backoff Cap & Merchant Portal Export/Domain Validation

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Crash on HTTP-Date/Malformed `Retry-After` & Non-Object JSON (`backend/fashx/commerce/shopify/client.py`):**
   - `float(retry_after)` raised `ValueError` on HTTP-date or invalid `Retry-After` headers; non-dict JSON payloads (e.g., `[]`) crashed on `payload.get("errors")`. Added `_parse_retry_after()` and `isinstance(payload, dict)` validation.
2. **Unbounded Worker Sleep on Large `Retry-After` (`backend/fashx/commerce/shopify/retry.py`):**
   - `delay = max(delay, exc.retry_after)` allowed a `3600`s header to block workers past Celery soft time limits. Clamped `retry_after` to `maximum_delay`.
3. **Silent Non-`COMPLETED` Export Download & Weak Shopify Domain Validation (`merchant-portal/src/`):**
   - `ExportsPage.tsx` now clears stale `downloadUrl` on filter changes and alerts when `latest.status !== "COMPLETED"`; `IntegrationsPage.tsx` validates `*.myshopify.com` strictly before submitting.

## Files Changed in Phase 13.23
- Modified: `backend/fashx/commerce/shopify/client.py`, `backend/fashx/commerce/shopify/retry.py`, `merchant-portal/src/features/exports/ExportsPage.tsx`, `merchant-portal/src/features/integrations/IntegrationsPage.tsx`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_23_shopify_retry_and_client.py`, Phase 13.23 task/dev logs.
- Untouched: `mobile/`, `static/widget/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
