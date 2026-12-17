from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.merchant_dashboard import ExportStatus, MerchantExport
from fashx.main import create_app
from fashx.merchant_dashboard.export_service import (
    MerchantExportService,
    build_overview_csv,
    safe_csv_cell,
)
from fashx.merchant_dashboard.schemas import ExportCreateRequest, SupportTicketCreate
from fashx.merchant_dashboard.support_service import MerchantSupportService


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, scalar: Any = None, items: list[Any] | None = None) -> None:
        self._scalar = scalar
        self._items = items or []

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[Any]:
        return self._items


class _FakeDB:
    def __init__(self, results: list[_Result]) -> None:
        self._results = list(results)
        self.added: list[Any] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return self._results.pop(0)


class _FakeStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put(self, key: str, data: bytes, content_type: str = "text/csv") -> None:
        self.objects[key] = data

    def signed_get_url(self, key: str, ttl_s: int = 300) -> str:
        return f"https://s3.example.com/exports/{key}?ttl={ttl_s}"


def test_csv_formula_injection_protection_and_export_isolation() -> None:
    assert safe_csv_cell("=CMD('calc')") == "'=CMD('calc')"
    assert safe_csv_cell("+SUM(A1:A2)") == "'+SUM(A1:A2)"
    assert safe_csv_cell("-1+1") == "'-1+1"
    assert safe_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert safe_csv_cell("Cotton Kurta") == "Cotton Kurta"

    csv_out = build_overview_csv(
        {
            "merchant_id": "m-1",
            "reporting_window": {
                "start_date": "2026-11-01",
                "end_date": "2026-11-28",
                "timezone": "Asia/Kolkata",
            },
            "total_products": 12,
            "active_products": 10,
            "image_assets_processed": 8,
            "image_assets_failed": 1,
        }
    )
    assert "schema_version,merchant_id,start_date" in csv_out
    assert "total_products,12" in csv_out
    assert "image_assets_processed,8" in csv_out
    assert "image_assets_failed,1" in csv_out

    merchant_a = uuid4()
    merchant_b = uuid4()
    storage = _FakeStorage()

    # Cross-tenant export lookup returns 404
    with pytest.raises(HTTPException) as not_found:
        _run(
            MerchantExportService(_FakeDB([_Result(scalar=None)]), storage).get_export(  # type: ignore[arg-type]
                merchant_id=merchant_b,
                export_id=uuid4(),
            )
        )
    assert not_found.value.status_code == 404

    # Expired export returns 410
    expired = MerchantExport(
        id=uuid4(),
        merchant_id=merchant_a,
        requested_by=uuid4(),
        export_type="overview",
        status=ExportStatus.COMPLETED.value,
        storage_key=f"merchant-exports/{merchant_a}/exp.csv",
        expires_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    with pytest.raises(HTTPException) as exp_exc:
        _run(
            MerchantExportService(_FakeDB([_Result(scalar=expired)]), storage).get_download_url(  # type: ignore[arg-type]
                merchant_id=merchant_a,
                export_id=expired.id,
            )
        )
    assert exp_exc.value.status_code == 410

    # Invalid metric list rejected
    with pytest.raises(HTTPException) as inv_exc:
        _run(
            MerchantExportService(_FakeDB([]), storage).create_export(  # type: ignore[arg-type]
                merchant_id=merchant_a,
                requested_by=uuid4(),
                payload=ExportCreateRequest(
                    export_type="overview",
                    start_date=date(2026, 11, 1),
                    end_date=date(2026, 11, 28),
                    metrics=["users_password_hash"],
                ),
            )
        )
    assert inv_exc.value.status_code == 422


def test_support_ticket_creation_and_dashboard_routes_mounted() -> None:
    merchant_id = uuid4()
    user_id = uuid4()
    db = _FakeDB([])
    ticket = _run(
        MerchantSupportService(db).create_ticket(  # type: ignore[arg-type]
            merchant_id=merchant_id,
            created_by=user_id,
            payload=SupportTicketCreate(
                category="ingestion",
                severity="high",
                title="Sync run stalled",
                description="Feed ingestion run did not complete within expected window.",
            ),
        )
    )
    assert ticket.merchant_id == merchant_id
    assert ticket.status == "OPEN"

    paths = set(create_app().openapi()["paths"].keys())
    for expected in (
        "/api/v1/merchant/dashboard/overview",
        "/api/v1/merchant/dashboard/catalog",
        "/api/v1/merchant/dashboard/ingestion",
        "/api/v1/merchant/dashboard/images",
        "/api/v1/merchant/dashboard/vto",
        "/api/v1/merchant/dashboard/engagement",
        "/api/v1/merchant/dashboard/usage",
        "/api/v1/merchant/dashboard/exports",
        "/api/v1/merchant/dashboard/exports/{export_id}/download",
        "/api/v1/merchant/dashboard/integrations",
        "/api/v1/merchant/dashboard/support",
    ):
        assert expected in paths
