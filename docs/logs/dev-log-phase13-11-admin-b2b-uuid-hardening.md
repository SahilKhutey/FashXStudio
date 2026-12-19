# Dev Log — Phase 13.11: Admin/B2B Fail-Closed UUID Hardening & Bandit B110 Cleanup

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Findings & Fixes
1. **Last Unguarded `UUID(principal.user_id)` Sites Closed:**
   - Replaced unguarded conversions in `b2b/auth/dependencies.py` (1), `b2b/tenants/router.py` (6), and `catalog/operations/router.py` `get_current_merchant_id` (2) with `parse_principal_uuid(principal)`.
   - Replaced `try/except Exception: pass` patterns in `catalog/operations/router.py` (7 sites via `_optional_actor_uuid`) and `catalog/metrics/router.py` (1 site) with narrow `(ValueError, TypeError, AttributeError)` handling.
   - Re-scanned all of `backend/fashx/` for `UUID(principal.user_id)` confirming zero unguarded calls remain.
2. **Test Fixes Along the Way:**
   - Initial `test_phase13_11_admin_b2b_uuid_hardening.py` collection failed on `ImportError: cannot import name 'AcceptInviteRequest'` (fixed to `AcceptInvitationRequest` with `min_length=16` token). Combined Phases 13.7–13.11 + `routes_snapshot` passed (`19 passed, 2 warnings in 15.50s`).

## Files Changed in Phase 13.11
- Modified: `backend/fashx/b2b/auth/dependencies.py`, `backend/fashx/b2b/tenants/router.py`, `backend/fashx/catalog/metrics/router.py`, `backend/fashx/catalog/operations/router.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_11_admin_b2b_uuid_hardening.py`, Phase 13.11 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `mobile/`, `database/`.
