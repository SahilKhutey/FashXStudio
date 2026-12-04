from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.merchant_dashboard import MerchantTryOnUsage
from database.models.tryon import TryOnJob
from fashx.merchant_dashboard.reporting_service import (
    MerchantReportingService,
    compute_latency_stats,
    reporting_bounds,
)


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, items: list[Any] | None = None) -> None:
        self._items = items or []

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[Any]:
        return self._items


class _FakeDB:
    def __init__(self, results: list[_Result]) -> None:
        self._results = list(results)

    async def execute(self, _stmt: Any) -> _Result:
        return self._results.pop(0)


def test_reporting_bounds_and_validation() -> None:
    start_utc, end_utc = reporting_bounds(
        date(2026, 11, 1),
        date(2026, 11, 1),
        "Asia/Kolkata",
    )
    assert end_utc - start_utc == timedelta(days=1)

    with pytest.raises(HTTPException) as exc_order:
        reporting_bounds(date(2026, 11, 10), date(2026, 11, 1), "Asia/Kolkata")
    assert exc_order.value.status_code == 422

    with pytest.raises(HTTPException) as exc_range:
        reporting_bounds(date(2025, 1, 1), date(2026, 11, 1), "Asia/Kolkata")
    assert exc_range.value.status_code == 422

    with pytest.raises(HTTPException) as exc_tz:
        reporting_bounds(date(2026, 11, 1), date(2026, 11, 2), "Invalid/Timezone")
    assert exc_tz.value.status_code == 422


def test_latency_and_vto_reporting_excludes_failed_jobs() -> None:
    assert compute_latency_stats([]) == (None, None, None)
    avg_s, p50_s, p95_s = compute_latency_stats([10.0, 20.0, 30.0])
    assert avg_s == 20.0
    assert p50_s == 20.0
    assert p95_s == 29.0

    merchant_id = uuid4()
    t0 = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)
    jobs = [
        TryOnJob(id=uuid4(), status="completed", created_at=t0, completed_at=t0 + timedelta(seconds=12)),
        TryOnJob(id=uuid4(), status="failed", created_at=t0, completed_at=t0 + timedelta(seconds=99)),
        TryOnJob(id=uuid4(), status="queued", created_at=t0, completed_at=None),
    ]
    summary = _run(
        MerchantReportingService(_FakeDB([_Result(items=jobs)])).get_vto_summary(  # type: ignore[arg-type]
            merchant_id,
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 28),
            timezone_name="UTC",
        )
    )
    assert summary.total_jobs == 3
    assert summary.successful_jobs == 1
    assert summary.failed_jobs == 1
    assert summary.pending_jobs == 1
    assert summary.average_completion_seconds == 12.0


def test_engagement_ctr_is_null_when_zero_impressions_and_usage_unavailable_when_empty() -> None:
    merchant_id = uuid4()
    eng = _run(
        MerchantReportingService(_FakeDB([_Result(items=[])])).get_engagement_summary(  # type: ignore[arg-type]
            merchant_id,
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 28),
            timezone_name="UTC",
        )
    )
    assert eng.impressions == 0
    assert eng.click_through_rate is None

    usage_empty = _run(
        MerchantReportingService(_FakeDB([_Result(items=[])])).get_usage_summary(  # type: ignore[arg-type]
            merchant_id,
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 28),
            timezone_name="UTC",
        )
    )
    assert usage_empty.allocation_status == "UNAVAILABLE"
    assert usage_empty.estimated_cost is None

    usage_partial = _run(
        MerchantReportingService(
            _FakeDB(
                [
                    _Result(
                        items=[
                            MerchantTryOnUsage(
                                id=uuid4(),
                                merchant_id=merchant_id,
                                job_reference="job-1",
                                provider="fashn_api",
                                model="v1",
                                usage_units=Decimal("2.0"),
                                estimated_cost=Decimal("0.15"),
                                invoiced_cost=None,
                                currency="USD",
                                pricing_version="v1",
                                allocation_status="PARTIAL",
                                outcome="completed",
                                occurred_at=datetime.now(UTC),
                            )
                        ]
                    )
                ]
            )  # type: ignore[arg-type]
        ).get_usage_summary(
            merchant_id,
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 28),
            timezone_name="UTC",
        )
    )
    assert usage_partial.allocation_status == "PARTIAL"
    assert usage_partial.invoiced_cost is None
    assert usage_partial.currency == "USD"
