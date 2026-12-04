from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from database.models.merchant_analytics import MerchantAnalyticsDaily
from fashx.analytics.merchant.aggregation import recompute_daily_aggregate
from fashx.analytics.merchant.enums import MerchantEventName
from fashx.analytics.merchant.service import MerchantAnalyticsService
from fashx.main import create_app
from fashx.workers.merchant_analytics_tasks import process_merchant_analytics_outbox


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, rows: list[tuple[Any, ...]] | None = None, scalar: Any = None) -> None:
        self._rows = rows or []
        self._scalar = scalar

    def all(self) -> list[tuple[Any, ...]]:
        return self._rows

    def scalar_one_or_none(self) -> Any:
        return self._scalar


class _FakeDB:
    def __init__(self, results: list[_Result]) -> None:
        self._results = list(results)
        self.added: list[Any] = []

    def get_bind(self) -> None:
        return None

    def add(self, obj: Any) -> None:
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return self._results.pop(0)


def test_summary_and_funnel_return_null_for_zero_denominators_and_no_sales_claims() -> None:
    tenant_id = uuid4()
    start_at = datetime(2026, 11, 25, 0, 0, tzinfo=UTC)
    end_at = datetime(2026, 12, 2, 0, 0, tzinfo=UTC)

    # Zero denominator returns None
    summary_zero = _run(
        MerchantAnalyticsService(_FakeDB([_Result(rows=[])])).get_summary(  # type: ignore[arg-type]
            tenant_id=tenant_id,
            start_at=start_at,
            end_at=end_at,
        )
    )
    metrics_zero = summary_zero["data"]["metrics"]
    assert metrics_zero["tryon_completion_rate"] is None
    assert metrics_zero["tryon_failure_rate"] is None
    assert summary_zero["data"]["data_quality"]["transaction_data_available"] is False
    assert "revenue" not in metrics_zero
    assert "orders" not in metrics_zero

    # Non-zero funnel calculations
    funnel_rows = [
        (MerchantEventName.WIDGET_IMPRESSION.value, 100),
        (MerchantEventName.PRODUCT_DETAIL_VIEWED.value, 50),
        (MerchantEventName.TRYON_STARTED.value, 20),
        (MerchantEventName.TRYON_COMPLETED.value, 16),
        (MerchantEventName.MERCHANT_REDIRECTED.value, 4),
    ]
    funnel = _run(
        MerchantAnalyticsService(_FakeDB([_Result(rows=funnel_rows)])).get_funnel(  # type: ignore[arg-type]
            tenant_id=tenant_id,
            start_at=start_at,
            end_at=end_at,
        )
    )
    assert funnel["rates"]["widget_to_detail_rate"] == 0.5
    assert funnel["rates"]["detail_to_tryon_rate"] == 0.4
    assert funnel["rates"]["tryon_completion_rate"] == 0.8
    assert funnel["rates"]["tryon_to_redirect_rate"] == 0.25
    assert funnel["transaction_data_available"] is False


def test_recompute_daily_aggregate_replaces_existing_counts_idempotently() -> None:
    tenant_id = uuid4()
    day = date(2026, 12, 1)
    existing = MerchantAnalyticsDaily(
        id=uuid4(),
        tenant_id=tenant_id,
        metric_date=day,
        dimension_type="OVERALL",
        dimension_id=None,
        widget_impressions=999,
        product_detail_views=999,
        tryon_started=999,
        tryon_completed=999,
        tryon_failed=999,
        merchant_redirects=999,
        product_saves=999,
    )
    db = _FakeDB(
        [
            _Result(rows=[(MerchantEventName.WIDGET_IMPRESSION.value, 12)]),
            _Result(scalar=existing),
        ]
    )
    updated = _run(recompute_daily_aggregate(db, tenant_id=tenant_id, metric_date=day))  # type: ignore[arg-type]
    assert updated.widget_impressions == 12
    assert updated.tryon_completed == 0


def test_outbox_worker_delivers_events_and_routes_are_mounted() -> None:
    tenant_id = uuid4()
    msg_ok = SimpleNamespace(
        id=uuid4(),
        event_type="merchant.tryon.started",
        payload={
            "tenant_id": str(tenant_id),
            "event_id": str(uuid4()),
            "occurred_at": (datetime.now(UTC) - timedelta(seconds=5)).isoformat(),
            "tryon_job_id": str(uuid4()),
            "properties": {"category": "kurtas"},
        },
    )
    msg_bad = SimpleNamespace(
        id=uuid4(),
        event_type="merchant.tryon.started",
        payload={"tenant_id": "not-a-uuid"},
    )

    processed_ids: list[Any] = []
    retried_ids: list[Any] = []

    class _OutboxRepo:
        async def claim_batch(self, **_kwargs: Any) -> list[Any]:
            return [msg_ok, msg_bad]

        async def mark_processed(self, msg_id: Any) -> None:
            processed_ids.append(msg_id)

        async def mark_retry_or_dead_letter(self, msg_id: Any) -> None:
            retried_ids.append(msg_id)

    db = _FakeDB([_Result(scalar=None)])
    res = _run(process_merchant_analytics_outbox(session=db, outbox_repository=_OutboxRepo()))  # type: ignore[arg-type]
    assert res == {"processed": 1, "failed": 1}
    assert processed_ids == [msg_ok.id]
    assert retried_ids == [msg_bad.id]

    paths = set(create_app().openapi()["paths"].keys())
    for expected in (
        "/api/v1/merchant/analytics/summary",
        "/api/v1/merchant/analytics/funnel",
        "/api/v1/merchant/analytics/timeseries",
        "/api/v1/merchant/analytics/events/impression",
        "/api/v1/merchant/analytics/events/pdp-view",
    ):
        assert expected in paths
