# Task Log — Phase 13.26: VTO Budget Kill-Switch/Amount Guards & Buy-Click Port/Query-Param Safety

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.26 uncommitted locally)
- **Status:** Local backend checks complete; `mobile/`, `static/widget/`, and `merchant-portal/` unchanged in Phase 13.26; Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **VTO Budget Kill-Switch & Amount Validation (`backend/fashx/tryon/billing/budget_service.py`):**
   - Rejected non-finite or non-positive `amount` in `reserve_budget` (`ValueError`) and non-finite or negative `actual_cost` in `commit_reservation` (`ValueError`) so invalid/negative amounts cannot bypass limits or credit spend.
   - Enforced `locked_budget.status == BudgetStatus.ACTIVE.value` in `reserve_budget` (raising `BudgetExceededError` when `SUSPENDED` or `EXCEEDED`) so operator kill-switches actually stop paid VTO inference.
   - Transitioned `budget.status` from `ACTIVE` to `EXCEEDED` in `commit_reservation` when `current_spend_usd >= hard_limit_amount`.
2. **Buy-Click Port Guard & Merchant Query-Param Preservation (`backend/fashx/commerce_wardrobe/application/create_buy_click.py`):**
   - Rejected non-`443` ports in `validate_retailer_url` (matching `shopify/redirect.py`).
   - Replaced `dict(parse_qsl(parsed.query))` with a list comprehension preserving duplicate and empty merchant query parameters (`keep_blank_values=True`), overwriting only the 5 attribution keys (`utm_source`, `utm_medium`, `utm_campaign`, `sub_id`, `click_id`).
   - Preserved `tracking_id` prefix contract `fashx_{user_id.hex[:8]}_` required by `tests/unit/test_rc06_buy_click.py`.
3. **Regression Tests:**
   - Added `tests/unit/test_phase13_26_budget_and_buy_click.py` (4 tests; previously `TryOnBudgetService` had no unit tests).

## Exact Verification Outputs
- **Backend static checks** (exit `0`):
  - `.venv\Scripts\ruff.exe check backend/fashx/tryon/billing/budget_service.py backend/fashx/commerce_wardrobe/application/create_buy_click.py tests/unit/test_phase13_26_budget_and_buy_click.py`: `All checks passed!`
  - `.venv\Scripts\mypy.exe ...`: `Success: no issues found in 2 source files`
  - `.venv\Scripts\python.exe -m bandit -q ...`: exit `0`
- **Backend pytest (`BypassSandbox: true`, exit `0`, Duration: `21s`):**
  - `python -m pytest -m "not db and not frozen" tests/unit/test_phase13_26_budget_and_buy_click.py tests/unit/test_rc06_buy_click.py tests/unit/test_rc06_retailer_url.py tests/unit/test_phase13_10_buy_click_takedown_and_uuid_parity.py tests/unit/test_affiliate_handoff.py tests/security/test_routes_snapshot.py`: `29 passed, 2 warnings in 17.92s`

## Unverified Locally (External / Environment Blockers)
- `mobile/` (unchanged in 13.26; latest verified suite remains Phase 13.17: `49 passed, 49 total`, `287 passed, 287 total`).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, live Shopify store, live widget storefront embed, and physical Android/iOS device testing.
