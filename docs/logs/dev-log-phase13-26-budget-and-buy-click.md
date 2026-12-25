# Dev Log — Phase 13.26: VTO Budget Kill-Switch/Amount Guards & Buy-Click Port/Query-Param Safety

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Unchecked `BudgetStatus` Kill-Switch & Negative/`NaN` Amounts (`backend/fashx/tryon/billing/budget_service.py`):**
   - `reserve_budget` ignored `locked_budget.status` (`SUSPENDED` / `EXCEEDED`) and did not reject non-positive or non-finite amounts; `commit_reservation` did not reject negative/non-finite `actual_cost` or transition `ACTIVE` -> `EXCEEDED` at the hard limit. Fixed all three.
2. **Non-443 Ports & Dropped Duplicate Query Params (`backend/fashx/commerce_wardrobe/application/create_buy_click.py`):**
   - `validate_retailer_url` allowed custom ports; `dict(parse_qsl(parsed.query))` dropped duplicate and blank merchant query parameters. Rejected ports outside `(None, 443)` and switched to list-based `parse_qsl(..., keep_blank_values=True)`.

## Files Changed in Phase 13.26
- Modified: `backend/fashx/tryon/billing/budget_service.py`, `backend/fashx/commerce_wardrobe/application/create_buy_click.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_26_budget_and_buy_click.py`, Phase 13.26 task/dev logs.
- Untouched: `mobile/`, `static/widget/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
