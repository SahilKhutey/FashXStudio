# Task Log — Phase 12.5: Measure Merchant Value

- **Branch**: `feat/phase04.5-photo-upload`
- **Milestone**: `P12-005-001 — Merchant Value Measurement Source-of-Truth and Integration Audit`
- **Overall Status**: `AUDITED & CONTRACTED — LIVE MERCHANT MEASUREMENTS NOT STARTED (HOLD)`

## Completed Tasks
1. Audited Phase 10.5 merchant analytics (`backend/fashx/analytics/merchant/service.py`, `contracts.py`), Phase 05 catalog/sync, Phase 07 `TryOnJob`, and Phase 06/10 redirect controls.
2. Added `backend/fashx/pilot/merchant_value_contracts.py` (`MerchantMetric`, `ValueEvidenceClassification`, `MerchantContinuationOutcome`, `MerchantValueOutcome`, `calculate_rate`, `PHASE_12_5_SOURCE_MAP`).
3. Created the 22-file Phase 12.5 documentation pack under `docs/phase-12/12.5-merchant-value/` (`12.5.00`–`12.5.15`, dictionary, contracts, test plan/results, evidence register, final assessment).
4. Added `tests/phase_12/test_12_5_merchant_value_audit.py` and verified all checks locally (`24 passed in 4.22s` across `tests/phase_12/`).

## Remaining Unverified / External Blockers
- Real merchant onboarding effort, live feed syncs, widget P50/P90/P95 performance, dashboard adoption, continuation decisions, willingness-to-pay evidence, and cost reconciliation remain `NOT MEASURED` / `NOT YET ASSESSED` until a real pilot merchant is onboarded.
