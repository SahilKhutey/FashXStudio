# Dev Log — Phase 13.21: Widget Backend `offer_id`/`result_key`/EXIF Fixes & Merchant Product HTTPS Validation

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Unhandled `500` on Malformed `offer_id` (`backend/fashx/b2b/widget.py`):**
   - `UUID(payload.offer_id)` threw `ValueError` instead of returning HTTP `422 INVALID_OFFER_ID`.
2. **Duplicate `/complete` Overwriting `VALIDATED` & Wrong Pre-Rotation Dimensions (`backend/fashx/b2b/widget_core/upload_service.py`):**
   - Calling `complete_reservation` again after the 5-minute TTL overwrote an already-`VALIDATED` upload to `EXPIRED`, `ImageOps.exif_transpose(img)` wasn't guarded for `None`, `img.load()` wasn't called before transpose, and `width_px`/`height_px` saved pre-rotation dimensions. Fixed all four.
3. **Wrong `TryOnArtifact` Attribute in `get_signed_result` (`backend/fashx/b2b/widget_core/tryon_service.py`):**
   - `TryOnArtifact` defines `result_key` and `artifact_key`, not `storage_key`. Updated lookup order to `result_key` -> `artifact_key` -> `storage_key` -> `job.artifact_key`.
4. **Unvalidated `image_url` in `MerchantProductPayload` (`backend/fashx/b2b/dashboard.py`):**
   - Added `@field_validator("image_url")` requiring `https://`, a valid hostname, and no embedded credentials.

## Files Changed in Phase 13.21
- Modified: `backend/fashx/b2b/widget.py`, `backend/fashx/b2b/widget_core/upload_service.py`, `backend/fashx/b2b/widget_core/tryon_service.py`, `backend/fashx/b2b/dashboard.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_21_widget_backend_and_dashboard.py`, Phase 13.21 task/dev logs.
- Untouched: `mobile/`, `static/widget/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
