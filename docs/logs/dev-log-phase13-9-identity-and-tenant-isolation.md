# Dev Log — Phase 13.9: Fail-Closed Identity Hardening, Search Error Hygiene & Merchant Tenant Cache Isolation

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Findings & Fixes
1. **Unguarded `UUID(principal.user_id)` Paths:**
   - Auditing backend routers surfaced raw `UUID(principal.user_id)` calls across `api/v1/me.py` (4 routes), `commerce_wardrobe/router.py` (6 routes), and `catalog/search/router.py` (4 routes). Centralized parsing into `parse_principal_uuid` in `backend/fashx/security/deps.py` so malformed external subjects fail closed with HTTP 401 (`ApiError`) instead of HTTP 500 `ValueError`.
2. **Search Error Leakage (`backend/fashx/catalog/search/router.py`):**
   - `semantic_search` and `visual_search` caught `Exception` and returned HTTP `400` with `str(exc)`, potentially leaking raw DB/internal errors to clients. Narrowed both handlers to `except ValueError`.
3. **Merchant Portal Cross-Tenant Cache Leak (`merchant-portal/src/auth/authContext.tsx`):**
   - `logout`, `handleUnloaded`, and `handleExpired` cleared `user` state without calling `setActiveMerchant(null)` or `queryClient.clear()`. Fixed all three so subsequent logins in the same tab cannot inherit cached queries or `X-Merchant-ID`.
4. **Test Fixes Along the Way:**
   - Fixed test imports/kwargs in `test_phase13_9_principal_uuid_and_search_errors.py`: `list_my_wardrobe` (not `list_wardrobe`), explicit primitive kwargs for direct `search_products` call, and `query_image_asset_id` (not `source_image_asset_id`). Re-ran cleanly (`7 passed, 2 warnings in 20.27s` with `tests/security/test_b2b_flag.py`).

## Files Changed in Phase 13.9
- Modified: `backend/fashx/security/deps.py`, `backend/fashx/api/v1/me.py`, `backend/fashx/commerce_wardrobe/router.py`, `backend/fashx/catalog/search/router.py`, `merchant-portal/src/auth/authContext.tsx`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_9_principal_uuid_and_search_errors.py`, Phase 13.9 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `mobile/`, `database/`.
