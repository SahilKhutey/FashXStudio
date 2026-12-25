# Dev Log — Phase 13.24: Shopify Pagination Cycle/Limit Guards & Mapper URL/Edge Hardening

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Cursor Cycles & Unchecked GraphQL Keys (`backend/fashx/commerce/shopify/pagination.py`):**
   - Previous pagination only compared `next_cursor == cursor`, leaving A → B → A loops and unbounded pages unguarded, and accessed `response.data["products"]` directly. Added `seen_cursors`, `max_pages` bounds, and defensive `.get(...)` guards.
2. **Unsafe `merchant_product_url`, Unencoded `handle` & Fragile Parsing (`backend/fashx/commerce/shopify/mapper.py`):**
   - `map_shopify_product` assumed every image edge had `node.url`; `shopify_mapped_to_source_product` accepted non-HTTPS `merchant_product_url` values and interpolated raw `handle`; `shopify_webhook_product_to_source_product` called `int(qty)` unguarded. Hardened all three.

## Files Changed in Phase 13.24
- Modified: `backend/fashx/commerce/shopify/pagination.py`, `backend/fashx/commerce/shopify/mapper.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_24_shopify_pagination_and_mapper.py`, Phase 13.24 task/dev logs.
- Untouched: `mobile/`, `static/widget/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
