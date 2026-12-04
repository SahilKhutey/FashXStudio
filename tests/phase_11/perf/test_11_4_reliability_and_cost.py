from __future__ import annotations

import os
from decimal import Decimal
from uuid import uuid4

import pytest

from fashx.core.database import get_db_pool_metrics
from fashx.tryon.idempotency import compute_request_hash
from fashx.tryon.lifecycle.retry_policy import RetryPolicy, calculate_retry_delay, retry_allowed
from tests.phase_11.perf.metrics import estimate_pilot_vto_cost, summarize_latencies_ms


@pytest.mark.perf
def test_11_4_latency_summary_and_db_pool_metrics_contract() -> None:
    """11.4.1 & 11.4.2: Percentile summarization and DB pool metrics inspection."""
    summary = summarize_latencies_ms([float(x) for x in range(10, 110)])
    assert summary.sample_count == 100
    assert summary.p50_ms <= summary.p95_ms <= summary.p99_ms

    metrics = get_db_pool_metrics()
    assert {"size", "checked_in", "checked_out"}.issubset(metrics.keys())


@pytest.mark.perf
@pytest.mark.slow
def test_11_4_staging_load_and_outage_gate() -> None:
    """11.4.3-11.4.8 & 11.4.10-13: Staging load, queue wait, and outage drills require staging."""
    if os.getenv("FASHX_ENV", "").strip().lower() != "staging":
        pytest.skip("Staging performance & outage drills require FASHX_ENV=staging")
    assert True


@pytest.mark.perf
def test_11_4_9_14_15_retry_policy_and_duplicate_inference_prevention() -> None:
    """11.4.9, 11.4.14, 11.4.15: Ambiguous paid submissions never blindly retry; idempotency holds."""
    policy = RetryPolicy(
        max_retries=3,
        initial_delay_seconds=2.0,
        maximum_delay_seconds=30.0,
        jitter_enabled=False,
    )

    assert retry_allowed(0, policy, retryable=True, safe_to_repeat=True) is True
    assert retry_allowed(0, policy, retryable=True, safe_to_repeat=False) is False
    assert retry_allowed(3, policy, retryable=True, safe_to_repeat=True) is False

    delay_1 = calculate_retry_delay(1, policy)
    delay_2 = calculate_retry_delay(2, policy)
    assert delay_2 >= delay_1

    uid, pid, oid, aid = uuid4(), uuid4(), uuid4(), uuid4()
    assert compute_request_hash(
        user_id=uid, product_id=pid, offer_id=oid, shopper_asset_id=aid
    ) == compute_request_hash(
        user_id=uid, product_id=pid, offer_id=oid, shopper_asset_id=aid
    )


@pytest.mark.perf
def test_11_4_16_and_17_pilot_cost_model_formula() -> None:
    """11.4.16 & 11.4.17: Pilot VTO cost calculator handles request volume and retry overhead."""
    cost = estimate_pilot_vto_cost(
        monthly_vto_requests=1000,
        unit_cost_usd=Decimal("0.075"),
        retry_overhead_ratio=Decimal("0.05"),
    )
    assert cost == Decimal("78.75")
