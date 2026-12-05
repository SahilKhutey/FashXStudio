"""Tests for Phase 12 restricted operator service and admin router."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from fashx.pilot.ops_router import router as pilot_ops_router
from fashx.pilot.ops_service import PilotOpsService
from fashx.security.deps import Principal, require_role
from fashx.security.errors import ApiError


def _run_sync(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


@pytest.mark.unit
def test_pilot_ops_definitions_and_readiness_fail_closed() -> None:
    defs = PilotOpsService.get_definitions()
    assert defs["shopper_metrics_version"] == "12.4.v1"
    assert defs["merchant_value_version"] == "12.5.v1"
    assert len(defs["shopper_metrics"]) == 16
    assert len(defs["merchant_value_sources"]) == 15

    readiness = PilotOpsService.get_readiness()
    assert readiness["release_gates_decision"] == "hold"
    assert readiness["launch_decision"] == "UNDECIDED"
    assert readiness["live_pilot_authorized"] is False
    assert len(readiness["unknown_gates"]) == 6


@pytest.mark.unit
def test_pilot_ops_router_requires_admin_role() -> None:
    paths = {getattr(r, "path", "") for r in pilot_ops_router.routes}
    assert "/pilot/admin/definitions" in paths
    assert "/pilot/admin/readiness" in paths
    assert "/pilot/admin/summary" in paths
    assert "/pilot/admin/analysis" in paths
    assert "/pilot/admin/quality" in paths
    assert len(pilot_ops_router.dependencies) == 1

    checker = require_role("admin")
    shopper = Principal(subject="sub-1", user_id=str(uuid4()), roles=frozenset({"user"}))
    with pytest.raises(ApiError) as exc_info:
        checker(shopper)
    assert exc_info.value.args[0] == 403

    admin = Principal(subject="sub-2", user_id=str(uuid4()), roles=frozenset({"admin"}))
    assert checker(admin).roles == frozenset({"admin"})


class _ScalarResult:
    def __init__(self, value: int) -> None:
        self._value = value

    def scalar(self) -> int:
        return self._value


class _StubAsyncSession:
    def __init__(self, counts: list[int]) -> None:
        self._counts = iter(counts)
        self.statements: list[str] = []

    async def execute(self, stmt) -> _ScalarResult:
        self.statements.append(str(stmt))
        return _ScalarResult(next(self._counts))


@pytest.mark.unit
def test_pilot_ops_live_summary_excludes_mock_and_computes_real_counts() -> None:
    empty_session = _StubAsyncSession([0, 0, 0, 0, 0, 0])
    empty = _run_sync(PilotOpsService(empty_session).get_live_summary())  # type: ignore[arg-type]
    assert empty["participants_enrolled"] == 0
    assert empty["vto_completion_rate_pct"] is None
    assert empty["transaction_data_available"] is False

    pop_session = _StubAsyncSession([1, 1, 0, 2, 1, 1])
    summary = _run_sync(PilotOpsService(pop_session).get_live_summary())  # type: ignore[arg-type]
    assert summary["participants_enrolled"] == 1
    assert summary["feedback_entries"] == 1
    assert summary["survey_responses"] == 0
    assert summary["tryon_jobs_eligible_non_mock"] == 2
    assert summary["tryon_jobs_completed_non_mock"] == 1
    assert summary["tryon_jobs_failed_non_mock"] == 1
    assert summary["vto_completion_rate_pct"] == 50.0
    assert summary["live_pilot_authorized"] is False
    # Verify non-mock provider filter is applied on TryOnJob queries
    assert any("provider !=" in sql for sql in pop_session.statements[3:])


class _RowsResult:
    def __init__(self, rows: list[tuple]) -> None:
        self._rows = rows

    def all(self) -> list[tuple]:
        return self._rows


class _StubRowsSession:
    def __init__(self, rows: list[tuple]) -> None:
        self._rows = rows

    async def execute(self, stmt) -> _RowsResult:
        return _RowsResult(self._rows)


@pytest.mark.unit
def test_pilot_ops_analysis_snapshot_percentiles_and_missing_timestamp_exclusion() -> None:
    empty = _run_sync(PilotOpsService(_StubRowsSession([])).get_analysis_snapshot())  # type: ignore[arg-type]
    assert empty["run"]["status"] == "HOLD"
    assert empty["eligible_completed_jobs"] == 0
    assert empty["latency_percentiles"]["end_to_end"]["p95_seconds"] is None

    t0 = datetime(2026, 12, 4, 4, 0, 0, tzinfo=UTC)
    rows = [
        # Valid job 1: queue=2s, inference=10s, output=2s, total=14s
        (t0, t0 + timedelta(seconds=2), t0 + timedelta(seconds=12), t0 + timedelta(seconds=14)),
        # Valid job 2: queue=4s, inference=20s, output=2s, total=26s
        (t0, t0 + timedelta(seconds=4), t0 + timedelta(seconds=24), t0 + timedelta(seconds=26)),
        # Missing completed_at -> must be excluded and counted (PA-014)
        (t0, t0 + timedelta(seconds=2), None, None),
    ]
    snap = _run_sync(PilotOpsService(_StubRowsSession(rows)).get_analysis_snapshot())  # type: ignore[arg-type]
    assert snap["run"]["status"] == "HOLD"
    assert snap["eligible_completed_jobs"] == 2
    assert snap["excluded_invalid_timestamps"] == 1
    assert snap["latency_percentiles"]["queue_wait"]["p50_seconds"] == 3.0
    assert snap["latency_percentiles"]["provider_inference"]["p50_seconds"] == 15.0
    assert snap["latency_percentiles"]["end_to_end"]["p50_seconds"] == 20.0
    assert snap["latency_percentiles"]["end_to_end"]["p95_seconds"] == 25.4


@pytest.mark.unit
def test_pilot_ops_quality_summary_and_g3_threshold() -> None:
    empty = _run_sync(PilotOpsService(_StubRowsSession([])).get_quality_summary())  # type: ignore[arg-type]
    assert empty["g3_threshold"] == 3.5
    assert empty["g3_met"] is False
    assert empty["tryon_first_realism"]["count"] == 0
    assert empty["tryon_first_realism"]["mean_score"] is None
    assert empty["tryon_first_realism"]["acceptable_share_3_to_5_pct"] is None

    rows = [
        ("tryon_first", {"looked_like_me": 2, "trust_for_buying": 2}),
        ("tryon_first", {"looked_like_me": 4, "trust_for_buying": 4}),
        ("tryon_first", {"looked_like_me": 5, "trust_for_buying": 5}),
        ("tryon_first", {"looked_like_me": 4, "trust_for_buying": 3}),
        ("feed_day5", {"relevance": 4, "found_my_size": True}),
    ]
    summary = _run_sync(PilotOpsService(_StubRowsSession(rows)).get_quality_summary())  # type: ignore[arg-type]
    assert summary["g3_met"] is True
    assert summary["survey_counts"] == {"tryon_first": 4, "feed_day5": 1, "end_of_pilot": 0}
    realism = summary["tryon_first_realism"]
    assert realism["count"] == 4
    assert realism["mean_score"] == 3.75
    assert realism["mean_trust_for_buying"] == 3.5
    assert realism["acceptable_share_3_to_5_pct"] == 75.0
    assert realism["strict_share_4_to_5_pct"] == 75.0
    assert realism["distribution"] == {"1": 0, "2": 1, "3": 0, "4": 2, "5": 1}
