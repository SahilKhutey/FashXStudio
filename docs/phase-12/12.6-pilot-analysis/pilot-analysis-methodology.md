# Pilot Analysis Methodology

1. Snapshot raw `events`, `tryon_jobs`, `pilot_participants`, `pilot_survey_responses`, `merchant_offers`, and billing records.
2. Clean retries (`deduplicate_events`) and classify population (`classify_population` -> `REAL_PILOT` only).
3. Compute Phase 12.4/12.5 metrics and latency percentiles (`compute_percentile`) with zero-denominator `None` guards.
4. Run device, category, image-condition, and complaint diagnostics; compare against pre-registered targets and `docs/release/gates.md`.
