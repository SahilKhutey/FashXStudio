# Task Log — Phase 11.4 Performance and Reliability Testing

- **Phase:** `11.4 — Performance and Reliability Testing`
- **Branch:** `feat/phase04.5-photo-upload`
- **Date:** `2026-12-04`
- **Status:** `LOCAL_IMPLEMENTED` (Local retry, idempotency, pool-metrics, latency-summary, and pilot-cost contract tests verified; staging load/outage drills remain `NOT RUN` / `BLOCKED`)

## Completed Tasks

1. Added `perf` marker to `pytest.ini`.
2. Created `tests/phase_11/perf/metrics.py` (`summarize_latencies_ms`, `estimate_pilot_vto_cost`) and `tests/phase_11/perf/test_11_4_reliability_and_cost.py`.
3. Created `docs/phase-11/11.4-performance-and-reliability/` (`README.md`, `11.4.01`–`11.4.04`).
4. Fixed `Principal(user_id=..., subject=..., roles=frozenset({"user"}))` in `tests/unit/ranking/test_ranking_api_and_evaluation.py` for `ci` `backend` job.
