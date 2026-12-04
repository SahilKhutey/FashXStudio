"""Tests for Phase 12 restricted operator service and admin router."""
from __future__ import annotations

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
