# Task Log — Phase 13.18: DPDP Storage Erasure Retry Safety, FASHN Pre-Submit Concurrency & Image Redirect Hygiene

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.18 uncommitted locally)
- **Status:** Local backend checks complete; `mobile/` and `merchant-portal/` unchanged in Phase 13.18; Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **DPDP Storage Erasure Outbox Retry Safety (`backend/fashx/integration/outbox.py`):**
   - Stopped marking `storage.delete_keys` / `StorageDeleteKeysRequested` and `StoragePurgeRequested` / `storage.purge_prefix` outbox records as `published_at = now` when `storage.delete` or `storage.delete_prefix` raises an exception.
   - Logged warnings with `exc_info=True`, incremented `rec.attempts`, and set capped exponential backoff (`min(300, 30 * 2**min(attempts, 4))` seconds) on `rec.next_attempt_at`, keeping failed erasure records pending for retry.
2. **Erasure Task & Key-Collection Honesty (`backend/fashx/application/erasure.py`):**
   - Replaced silent `except Exception: pass` blocks on `user_media` / `media_uploads` key collection with `logger.warning(..., exc_info=True)`.
   - Tracked `failed_ops` in `execute_storage_erasure_task` and raised `RuntimeError` if any storage deletion fails instead of returning a completion HMAC audit hash for unerased files.
3. **FASHN Pre-Submit Concurrency Cap, JSON Guard & Download SSRF Hardening (`backend/fashx/infrastructure/tryon/fashn_api.py`):**
   - Moved `acquire_prediction_slot()` before `self._http.post("/run", ...)` so concurrent bursts cannot spend API credits past `max_concurrent_predictions`; released the slot on transport errors, unexpected exceptions, HTTP `>=400`, invalid JSON, and rejected payloads.
   - Guarded `r.json()` in `submit()` and `collect()` against `ValueError`, raising retryable `TryOnError("provider_invalid_response", ...)`.
   - Hardened `_download()` URL check to normalize hostname casing/trailing dot and reject `u.username`, `u.password`, and ports other than `None`/`443`.
   - Added `close()` to clean up `self._http` and `self._dl`.
4. **Image Fetcher Redirect Hygiene (`backend/fashx/catalog/images/fetcher.py`):**
   - Switched redirect host extraction to `(loc_parsed.hostname or "").lower()` and replaced silent `except Exception: pass` with `logger.warning(...)`.
5. **Regression Tests:**
   - Added `tests/unit/test_phase13_18_erasure_and_fashn_hardening.py` (4 tests).

## Exact Verification Outputs
- **Backend static checks** (exit `0` for `ruff`/`mypy`; Bandit had 0 `B110` issues and 4 pre-existing findings):
  - `.venv\Scripts\ruff.exe check ...`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 4 source files`
  - `.venv\Scripts\python.exe -m bandit -q ...`: exit `1` — 3 pre-existing `B608` Low-confidence hardcoded allowlist SQL warnings in `erasure.py` lines 226/313/324, 1 pre-existing `B311` polling jitter warning in `fashn_api.py` line 430; `0` `B110` issues.
- **Backend pytest (Phase 13.18 + FASHN/adapter/erasure/route snapshot suites, `BypassSandbox: true`):**
  - Initial combined run (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_18_erasure_and_fashn_hardening.py tests/unit/test_fashn_adapter.py tests/unit/test_fashn_live_provider.py tests/unit/test_tryon_adapters.py tests/integration/test_erasure.py tests/security/test_routes_snapshot.py`): `1 failed, 51 passed, 8 deselected, 1 xfailed, 2 warnings in 41.84s` (failure was test mock `session` triggering `getattr(session, "session", session)` inside `run_outbox_worker_once`; xfail = `test_delete_me_deletes_supabase_auth_user`).
  - Re-run after wrapping mock `session` in `SimpleNamespace(session=session)` (`python -m pytest -m "not db and not frozen" tests/unit/test_phase13_18_erasure_and_fashn_hardening.py`, exit `0`): `4 passed, 2 warnings in 4.80s`.

## Unverified Locally (External / Environment Blockers)
- `mobile/`: unchanged in Phase 13.18 (latest verified suite remains Phase 13.17: `49 passed, 49 total` / `287 passed, 287 total`).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
