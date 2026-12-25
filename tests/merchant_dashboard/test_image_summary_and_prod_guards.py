from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

import pytest

from database.models.catalog import IngestRun
from database.models.catalog_image import ImageAssetStatus
from fashx.catalog.adapters import (
    AffiliateApiAdapter,
    FeedAdapter,
    MerchantApiAdapter,
    PartnerExportAdapter,
)
from fashx.core.settings import Settings
from fashx.main import create_app
from fashx.merchant_dashboard.reporting_service import MerchantReportingService


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, *, rows: list[tuple[Any, Any]] | None = None, scalar: Any = 0, items: list[Any] | None = None) -> None:
        self._rows = rows or []
        self._scalar = scalar
        self._items = items or []

    def all(self) -> list[Any]:
        return self._rows if self._rows else self._items

    def scalars(self) -> _Result:
        return self

    def scalar_one(self) -> Any:
        return self._scalar


class _FakeDB:
    def __init__(self, results: list[_Result]) -> None:
        self._results = list(results)

    async def execute(self, _stmt: Any) -> _Result:
        return self._results.pop(0)


def test_image_summary_and_overview_aggregate_persisted_statuses() -> None:
    merchant_id = uuid4()
    status_rows = [
        (ImageAssetStatus.ACTIVE, 7),
        (ImageAssetStatus.REJECTED, 2),
        (ImageAssetStatus.DELETION_FAILED, 1),
        (ImageAssetStatus.PENDING, 3),
        (ImageAssetStatus.DELETION_PENDING, 1),
        (ImageAssetStatus.SUSPENDED, 2),
        (ImageAssetStatus.DELETED, 9),
    ]
    summary = _run(
        MerchantReportingService(_FakeDB([_Result(rows=status_rows)])).get_image_summary(  # type: ignore[arg-type]
            merchant_id
        )
    )
    assert summary.ready_images == 7
    assert summary.failed_images == 3
    assert summary.pending_images == 4
    assert summary.blocked_images == 2
    assert summary.total_images == 16

    run = IngestRun(
        id=uuid4(),
        source_id=uuid4(),
        merchant_id=merchant_id,
        status="completed",
        started_at=datetime.now(UTC),
        counts={"fetched": 12, "inserted": 5, "updated": 4, "quarantined": 3},
    )
    overview_db = _FakeDB(
        [
            _Result(scalar=5),  # total_products
            _Result(scalar=4),  # active_products
            _Result(items=[run]),  # ingestion runs
            _Result(rows=status_rows),  # image assets
            _Result(items=[]),  # tryon jobs
            _Result(items=[]),  # engagement events
            _Result(items=[]),  # usage rows
        ]
    )
    overview = _run(
        MerchantReportingService(overview_db).get_overview(  # type: ignore[arg-type]
            merchant_id,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 17),
            timezone_name="UTC",
        )
    )
    assert overview.image_assets_processed == 7
    assert overview.image_assets_failed == 3
    assert overview.total_products == 5
    assert overview.active_products == 4

    ingestion_summary = _run(
        MerchantReportingService(_FakeDB([_Result(items=[run])])).get_ingestion_summary(  # type: ignore[arg-type]
            merchant_id
        )
    )
    assert ingestion_summary.runs[0].fetched == 12
    assert ingestion_summary.runs[0].inserted == 5
    assert ingestion_summary.runs[0].updated == 4
    assert ingestion_summary.runs[0].rejected == 3


@pytest.mark.parametrize(
    "adapter_cls",
    [AffiliateApiAdapter, FeedAdapter, MerchantApiAdapter, PartnerExportAdapter],
)
def test_unimplemented_catalog_adapters_fail_closed(adapter_cls: type[Any]) -> None:
    adapter = adapter_cls(session=object(), source_id=uuid4())

    async def _allow() -> None:
        return None

    adapter.verify_read_permission = _allow
    with pytest.raises(NotImplementedError):
        _run(adapter.fetch_batch())


def test_visual_demo_router_excluded_in_production_and_present_in_dev() -> None:
    dev_paths = create_app(Settings(_env_file=None, env="dev", app_env="development")).openapi()["paths"]
    assert any(p.startswith("/api/v1/visual/") for p in dev_paths)

    prod_settings = Settings(
        _env_file=None,
        env="prod",
        app_env="production",
        repo_backend="sql",
        storage_backend="s3",
        enable_b2b=False,
        enable_frozen=False,
        s3_bucket="fashx-prod-bucket",
        s3_use_iam_role=True,
        auth_mode="jwks",
        auth_jwks_url="https://auth.example.com/.well-known/jwks.json",
        tryon_provider="fashn_api",
        fashn_api_key="test-key-placeholder",
        redis_url="rediss://redis.fashx.internal:6379/0",
        database_url="postgresql+asyncpg://app:pass@db.fashx.internal:5432/fashx",
        cors_origins=["https://app.fashx.com"],
        privacy_url="https://fashx.com/privacy",
        terms_url="https://fashx.com/terms",
    )
    prod_paths = create_app(prod_settings).openapi()["paths"]
    assert not any(p.startswith("/api/v1/visual/") for p in prod_paths)
