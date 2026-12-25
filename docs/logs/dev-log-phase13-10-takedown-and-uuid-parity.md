# Dev Log — Phase 13.10: Buy-Click Takedown Enforcement, Outbox Logging & Remaining Shopper/Pilot/Account UUID Hardening

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Findings & Fixes
1. **Buy-Click Takedown Gap (`backend/fashx/commerce_wardrobe/application/create_buy_click.py`):**
   - `customer_router.py` filtered out `status != "ACTIVE"` and `takedown_status != "NONE"` offers, while `CreateBuyClickUseCase` only checked `in_stock`. Added matching `status`/`takedown_status` checks so stale/cached taken-down offers cannot redirect shoppers.
2. **Remaining Shopper/Pilot/Account UUID Parsing:**
   - Replaced raw `UUID(principal.user_id)` with `parse_principal_uuid(principal)` in `pilot/router.py` (4 routes), `tryon/router.py` (`submit_tryon_job`), and `recommendation/feed_router.py` (deduplicated helper).
   - Added `_optional_user_uuid(principal)` in `account/router.py` (8 routes) so external non-UUID subjects fall through cleanly to `(provider, subject)` resolution instead of crashing with HTTP 500.
3. **Bandit B110 Fixed (`backend/fashx/tryon/router.py`):**
   - Initial Bandit run caught pre-existing `try/except Exception: pass` (`B110`, Low/High) at line 203 when marking `vto.job.queued` outbox records published. Replaced `pass` with `logger.warning(..., exc_info=True)`; re-ran `ruff`, `mypy`, `bandit` (exit `0`), and `tests/unit/tryon/lifecycle` + Phase 13.10 tests (`98 passed, 2 warnings in 32.26s`).
4. **Remaining Admin/B2B UUID Sites (noted, not changed in this batch):**
   - `b2b/tenants/router.py`, `b2b/auth/dependencies.py`, `catalog/operations/router.py`, `catalog/metrics/router.py`, and `merchant_dashboard/dependencies.py` still use `UUID(principal.user_id)` (deferred as separate admin/B2B hardening).

## Files Changed in Phase 13.10
- Modified: `backend/fashx/commerce_wardrobe/application/create_buy_click.py`, `backend/fashx/account/router.py`, `backend/fashx/pilot/router.py`, `backend/fashx/tryon/router.py`, `backend/fashx/recommendation/feed_router.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_10_buy_click_takedown_and_uuid_parity.py`, Phase 13.10 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `mobile/`, `database/`.
