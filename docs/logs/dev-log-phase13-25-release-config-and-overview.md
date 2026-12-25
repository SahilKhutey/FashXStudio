# Dev Log — Phase 13.25: Release Config Credential Redaction & Merchant Overview UX Fix

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Plaintext DB/Redis Credentials in Startup `ValueError` (`backend/fashx/core/release_config.py`):**
   - `validate_release_config` included raw `config.database_url` and `config.redis_url` in error strings. Replaced both with scheme-only values (`parsed_db.scheme` / `parsed_redis.scheme`).
2. **Off-by-One `"Today"` Filter & Unmounted Period Selector (`merchant-portal/src/features/overview/DashboardPage.tsx`):**
   - `"Today"` (`days=1`) subtracted 1 full day (querying 2 days); loading/error early returns unmounted the period selector. Fixed to `Math.max(0, days - 1)` and rendered the header persistently.

## Files Changed in Phase 13.25
- Modified: `backend/fashx/core/release_config.py`, `merchant-portal/src/features/overview/DashboardPage.tsx`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_25_release_config_redaction.py`, Phase 13.25 task/dev logs.
- Untouched: `mobile/`, `static/widget/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
