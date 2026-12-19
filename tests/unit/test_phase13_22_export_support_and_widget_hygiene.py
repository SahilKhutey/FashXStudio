"""Phase 13.22 regression tests for CSV injection, export cleanup, support limit, and widget event hygiene."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.merchant_dashboard import ExportStatus, MerchantExport
from database.models.tenant import MerchantStatus, WidgetSession, WidgetSessionStatus
from fashx.b2b.widget_core.analytics_service import sanitize_event_context
from fashx.b2b.widget_core.session_service import WidgetSessionService
from fashx.merchant_dashboard.export_service import MerchantExportService, safe_csv_cell
from fashx.merchant_dashboard.schemas import ExportCreateRequest
from fashx.merchant_dashboard.support_service import MerchantSupportService


def test_safe_csv_cell_blocks_newline_and_whitespace_prefixed_formulas() -> None:
    assert safe_csv_cell("\n=CMD('calc')") == "'\n=CMD('calc')"
    assert safe_csv_cell("  =SUM(A1:A2)") == "'  =SUM(A1:A2)"
    assert safe_csv_cell("\t@SUM(A1)") == "'\t@SUM(A1)"
    assert safe_csv_cell("Normal Title") == "Normal Title"


def test_sanitize_event_context_strips_nested_secrets_and_caps_depth() -> None:
    cleaned = sanitize_event_context(
        {
            "widget_version": "2.0.0",
            "authorization": "Bearer secret",
            "nested": {
                "ok": "value",
                "session_token": "wses_secret",
                "items": [{"cookie": "sid=1", "step": 1}],
            },
            "too_deep": {"a": {"b": {"c": {"d": "x"}}}},
        }
    )
    assert cleaned["widget_version"] == "2.0.0"
    assert "authorization" not in cleaned
    assert cleaned["nested"]["ok"] == "value"
    assert "session_token" not in cleaned["nested"]
    assert cleaned["nested"]["items"] == [{"step": 1}]


@pytest.mark.asyncio
async def test_export_cleans_orphan_csv_on_db_error_and_flushes_expired_status() -> None:
    merchant_id = uuid4()
    storage = MagicMock()
    db_fail = SimpleNamespace(add=MagicMock(), flush=AsyncMock(side_effect=RuntimeError("db fail")))
    fake_overview = SimpleNamespace(model_dump=lambda: {"merchant_id": str(merchant_id), "reporting_window": {}})

    with patch(
        "fashx.merchant_dashboard.export_service.MerchantReportingService.get_overview",
        new=AsyncMock(return_value=fake_overview),
    ):
        with pytest.raises(RuntimeError, match="db fail"):
            await MerchantExportService(db_fail, storage).create_export(
                merchant_id=merchant_id,
                requested_by=uuid4(),
                payload=ExportCreateRequest(
                    export_type="overview",
                    start_date=date(2026, 12, 1),
                    end_date=date(2026, 12, 2),
                ),
            )
    storage.delete.assert_called_once()

    expired = MerchantExport(
        id=uuid4(),
        merchant_id=merchant_id,
        requested_by=uuid4(),
        export_type="overview",
        status=ExportStatus.COMPLETED.value,
        storage_key=f"merchant-exports/{merchant_id}/x.csv",
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
    )
    res_mock = MagicMock()
    res_mock.scalar_one_or_none.return_value = expired
    db_exp = SimpleNamespace(execute=AsyncMock(return_value=res_mock), flush=AsyncMock())

    with pytest.raises(HTTPException) as exc:
        await MerchantExportService(db_exp, storage).get_download_url(
            merchant_id=merchant_id,
            export_id=expired.id,
        )
    assert exc.value.status_code == 410
    assert expired.status == ExportStatus.EXPIRED.value
    db_exp.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_support_list_tickets_clamps_limit_and_expired_widget_session_flushes() -> None:
    captured_sql = ""

    async def fake_execute(stmt):
        nonlocal captured_sql
        captured_sql = str(stmt)
        r = MagicMock()
        r.scalars.return_value.all.return_value = []
        return r

    db_support = SimpleNamespace(execute=AsyncMock(side_effect=fake_execute))
    await MerchantSupportService(db_support).list_tickets(merchant_id=uuid4(), limit=999)
    assert "LIMIT" in captured_sql.upper()

    expired_sess = WidgetSession(
        id=uuid4(),
        tenant_id=uuid4(),
        widget_config_id=None,
        session_token="h",
        token_hash="h",
        shopper_ip_hash="ip",
        external_product_id="p1",
        status=WidgetSessionStatus.ACTIVE.value,
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
    )
    tenant = SimpleNamespace(status=MerchantStatus.ACTIVE.value)
    r_sess = MagicMock()
    r_sess.first.return_value = (expired_sess, tenant)
    db_sess = SimpleNamespace(execute=AsyncMock(return_value=r_sess), flush=AsyncMock())

    with pytest.raises(HTTPException) as exc:
        await WidgetSessionService(db_sess).resolve_session("wses_tok")
    assert exc.value.status_code == 401
    assert expired_sess.status == WidgetSessionStatus.EXPIRED.value
    db_sess.flush.assert_awaited_once()
