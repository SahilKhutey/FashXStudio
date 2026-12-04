# Merchant Value Data Contracts

- **Contracts**:
  - `backend/fashx/pilot/merchant_value_contracts.py`: `MerchantMetric`, `ValueEvidenceClassification`, `MerchantContinuationOutcome`, `MerchantValueOutcome`, `calculate_rate`.
  - `backend/fashx/analytics/merchant/contracts.py`: `WidgetImpressionRequest`, `ProductDetailViewRequest`, `MerchantEventRecord` (`extra="forbid"`, `tenant_id`, `merchant_offer_id`, `tryon_job_id`, `redirect_id`).
- **Integrity Rules**: Server-generated UTC timestamps, no client-trusted `merchant_id` for tenant ownership, deduplicated retries, zero shopper PII/photos in merchant exports.
