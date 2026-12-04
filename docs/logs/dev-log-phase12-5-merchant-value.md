# Dev Log — Phase 12.5: Measure Merchant Value

## Source-of-Truth Audit (`P12-005-001`)
- Reused `backend/fashx/analytics/merchant/service.py` (`MerchantAnalyticsService`, `safe_rate`, `transaction_data_available: False`) and `contracts.py` (`WidgetImpressionRequest`, `ProductDetailViewRequest`, `MerchantEventRecord` with `extra="forbid"` and `tenant_id` scoping) instead of creating a parallel analytics store.
- Added `backend/fashx/pilot/merchant_value_contracts.py` (`12.5.v1` `PHASE_12_5_SOURCE_MAP`, `MerchantMetric`, `ValueEvidenceClassification`, `MerchantContinuationOutcome`, `MerchantValueOutcome`, and `calculate_rate` with zero-denominator `None` guard and invalid-numerator rejection).

## Verification Commands & Outputs
```text
python scripts/docs_lint.py
docs lint ok

ruff check backend/fashx/pilot/merchant_value_contracts.py tests/phase_12
All checks passed!

mypy backend/fashx/pilot/merchant_value_contracts.py tests/phase_12
mypy.ini: note: unused section(s): [mypy-workers.*], [mypy-schemas.visual.*], [mypy-eval.*]
Success: no issues found in 7 source files

python -m pytest --noconftest tests/phase_12/ -q -p no:cacheprovider
24 passed in 4.22s
```
