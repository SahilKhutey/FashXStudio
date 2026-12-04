# Dev Log — Phase 11.4 Performance and Reliability Testing

## Summary

Implemented Phase 11.4 performance and reliability contract tests (`tests/phase_11/perf/`), documentation (`docs/phase-11/11.4-performance-and-reliability/`), and fixed the `Principal` `roles` argument in `tests/unit/ranking/test_ranking_api_and_evaluation.py`.

## Engineering Notes

- **No Fabricated Benchmarks:** Staging load (`k6_feed_load.js`), outage/chaos drills (`11.4.10`–`11.4.13`), and live VTO provider latency (`11.4.5`–`11.4.8`) are explicitly recorded as `NOT RUN` / `BLOCKED` until executed in staging.
- **Retry & Duplicate-Inference Guard:** `test_11_4_9_14_15_retry_policy_and_duplicate_inference_prevention` directly verifies `retry_allowed(..., safe_to_repeat=False) is False` and deterministic `compute_request_hash(...)`.
