# Dev Log — Phase 13.13: CORS Preflight Fix for Merchant Portal, B2B & Widget + Full Non-DB Security Sweep

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bug Found & Fixed
1. **Blocked Browser Preflights (`backend/fashx/main.py`):**
   - `CORSMiddleware.allow_headers` omitted `Accept`, `X-Merchant-ID` (sent by `merchant-portal/src/api/client.ts`), `X-Tenant-ID` (used by B2B tenant endpoints), and `X-Widget-Session` (used by widget analytics). In any real browser, cross-origin requests sending those headers would fail CORS preflight. Added all four headers while keeping explicit allowlists (no wildcard `*`).
2. **Broad Local Security Verification:**
   - Executed Phases 13.7–13.13 unit suites together with all non-DB, non-frozen `tests/security` suites: `138 passed, 1 skipped, 3 warnings in 81.66s (0:01:21)`.

## Files Changed in Phase 13.13
- Modified: `backend/fashx/main.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_13_cors_preflight_headers.py`, Phase 13.13 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `mobile/`, `database/`.
