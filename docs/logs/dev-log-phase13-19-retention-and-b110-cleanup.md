# Dev Log — Phase 13.19: Retention Wardrobe Cascade Guard, EXIF `None` Crash Fix & Zero Backend `B110` Sweep

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Saved-Wardrobe Cascade Deletion Risk & False Count (`backend/fashx/application/retention.py`):**
   - `cleanup_unsaved_tryons` excluded saved artifacts individually (`WHERE a.id NOT IN (...)`) before deleting parent rows from `tryon_jobs`, which would cascade-delete saved sibling artifacts belonging to the same job. Added a job-level `NOT EXISTS` filter, deduplicated `job_ids` and `storage_keys`, and counted `storage_keys_purged` only when `storage.delete` is actually invoked.
2. **`exif_transpose` Returning `None` Crash (`backend/fashx/profile/images/prepare_photo.py`):**
   - Replaced `img = ImageOps.exif_transpose(img)` with a `None` guard so `img` is never overwritten with `None` before `img.mode`.
3. **Final 6 Bandit `B110` Silent Catches (`backend/fashx/`):**
   - Logged structured warnings across `gateway/middleware.py`, `catalog/embeddings/preprocessing.py`, `catalog/enrichment/orchestrator.py`, `catalog/images/pipeline.py`, `media/validation.py`, and `profile/images/prepare_photo.py`. Full scan `bandit -q -t B110 -r backend/fashx` now exits `0`.

## Files Changed in Phase 13.19
- Modified: `backend/fashx/application/retention.py`, `backend/fashx/profile/images/prepare_photo.py`, `backend/fashx/gateway/middleware.py`, `backend/fashx/catalog/embeddings/preprocessing.py`, `backend/fashx/catalog/enrichment/orchestrator.py`, `backend/fashx/catalog/images/pipeline.py`, `backend/fashx/media/validation.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_19_retention_and_b110_cleanup.py`, Phase 13.19 task/dev logs.
- Untouched: `mobile/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
