# Dev Log — Phase 13.18: DPDP Storage Erasure Retry Safety, FASHN Pre-Submit Concurrency & Image Redirect Hygiene

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Outbox Silently Dropped Failed DPDP Storage Deletions (`backend/fashx/integration/outbox.py`):**
   - `run_outbox_worker_once` caught every exception from `storage.delete` / `storage.delete_prefix` with `except Exception: pass` and still set `rec.published_at = now`, permanently abandoning deletion of personal photos on transient S3 errors. Now logs warning, increments `attempts`, applies capped exponential backoff on `next_attempt_at`, and leaves `published_at` unset for retry.
2. **Silent Erasure Task Completion & Key-Collection Catches (`backend/fashx/application/erasure.py`):**
   - `execute_storage_erasure_task` swallowed deletion errors and returned an HMAC completion hash as if deletion succeeded; `user_media` / `media_uploads` key queries swallowed errors silently. Added warnings on key collection and raised `RuntimeError` in `execute_storage_erasure_task` when any storage delete fails.
3. **FASHN Concurrency Enforced *After* Paid `POST /run` (`backend/fashx/infrastructure/tryon/fashn_api.py`):**
   - `submit()` called `acquire_prediction_slot()` after `POST /run` and swallowed `TryOnError`, while `collect()` released the slot unconditionally. Moved `acquire_prediction_slot()` before `POST /run` with rollback on error/rejection, guarded `r.json()` against `ValueError`, tightened `_download()` URL checks (lowercase/rstrip dot, reject credentials/custom ports), and added `close()`.
4. **Image Redirect Hostname & Silent Catch (`backend/fashx/catalog/images/fetcher.py`):**
   - Replaced `.netloc.split(":")[0].lower()` with `(loc_parsed.hostname or "").lower()` and replaced `except Exception: pass` with `logger.warning(...)`.

## Files Changed in Phase 13.18
- Modified: `backend/fashx/integration/outbox.py`, `backend/fashx/application/erasure.py`, `backend/fashx/infrastructure/tryon/fashn_api.py`, `backend/fashx/catalog/images/fetcher.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_18_erasure_and_fashn_hardening.py`, Phase 13.18 task/dev logs.
- Untouched: `mobile/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
