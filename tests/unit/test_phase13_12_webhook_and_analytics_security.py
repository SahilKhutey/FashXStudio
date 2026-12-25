from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from fashx.analytics.merchant.contracts import WidgetImpressionRequest
from fashx.api.v1.merchant_analytics import (
    _analytics_pseudonym_secret,
    ingest_widget_impression,
)
from fashx.commerce.shopify.webhook_processor import process_webhook_delivery


def _session_ctx(session: MagicMock) -> MagicMock:
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=session)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


@pytest.mark.asyncio
async def test_inventory_webhook_does_not_resurrect_delisted_or_taken_down_offers() -> None:
    delivery_id = uuid4()
    integration_id = uuid4()
    merchant_id = uuid4()
    delivery = SimpleNamespace(
        id=delivery_id,
        integration_id=integration_id,
        merchant_id=merchant_id,
        shop_domain="brand.myshopify.com",
        topic="inventory_levels/update",
        payload={"product_id": 12345, "available": 10},
        status="RECEIVED",
        failure_code=None,
        processed_at=None,
    )

    executed_statements: list[str] = []

    session = MagicMock()
    session.get = AsyncMock(side_effect=lambda model, _id: delivery if model.__name__ == "ShopifyWebhookDelivery" else None)
    session.scalar = AsyncMock(return_value=None)
    session.commit = AsyncMock()

    async def _capture_execute(stmt: object) -> MagicMock:
        executed_statements.append(str(stmt))
        return MagicMock()

    session.execute = AsyncMock(side_effect=_capture_execute)
    factory = MagicMock(side_effect=lambda: _session_ctx(session))

    outcome = await process_webhook_delivery(factory, delivery_id)

    assert outcome == "PROCESSED"
    assert len(executed_statements) == 1
    sql = executed_statements[0]
    assert "takedown_status" in sql
    assert "status !=" in sql or "status <>" in sql


@pytest.mark.asyncio
async def test_scopes_update_webhook_persists_normalized_granted_scopes() -> None:
    delivery_id = uuid4()
    integration_id = uuid4()
    merchant_id = uuid4()
    integration = SimpleNamespace(
        id=integration_id,
        source_id=None,
        granted_scopes=["read_products"],
    )
    delivery = SimpleNamespace(
        id=delivery_id,
        integration_id=integration_id,
        merchant_id=merchant_id,
        shop_domain="brand.myshopify.com",
        topic="app/scopes_update",
        payload={"current": ["write_products", "read_products", "read_products", ""]},
        status="RECEIVED",
        failure_code=None,
        processed_at=None,
    )

    session = MagicMock()

    async def _get(model: type, _id: object) -> object:
        if model.__name__ == "ShopifyWebhookDelivery":
            return delivery
        if model.__name__ == "CommerceIntegration":
            return integration
        return None

    session.get = AsyncMock(side_effect=_get)
    session.scalar = AsyncMock(return_value=None)
    session.commit = AsyncMock()
    factory = MagicMock(side_effect=lambda: _session_ctx(session))

    outcome = await process_webhook_delivery(factory, delivery_id)

    assert outcome == "PROCESSED"
    assert integration.granted_scopes == ["read_products", "write_products"]


def test_analytics_pseudonym_secret_uses_configured_secret_and_fails_closed_in_prod() -> None:
    with patch(
        "fashx.api.v1.merchant_analytics.get_settings",
        return_value=SimpleNamespace(
            auth_jwt_secret=SecretStr("super-secret-value"),
            is_production=True,
        ),
    ):
        assert _analytics_pseudonym_secret() == b"super-secret-value"

    with patch(
        "fashx.api.v1.merchant_analytics.get_settings",
        return_value=SimpleNamespace(auth_jwt_secret=None, is_production=True),
    ):
        with pytest.raises(HTTPException) as exc_info:
            _analytics_pseudonym_secret()
        assert exc_info.value.status_code == 503

    with patch(
        "fashx.api.v1.merchant_analytics.get_settings",
        return_value=SimpleNamespace(auth_jwt_secret=None, is_production=False),
    ):
        assert _analytics_pseudonym_secret() == b"fashx-widget-analytics"


@pytest.mark.asyncio
async def test_ingest_widget_impression_rejects_missing_widget_session_token() -> None:
    payload = WidgetImpressionRequest(
        event_id=uuid4(),
        occurred_at=datetime.now(UTC),
        widget_session_token="                ",
        merchant_offer_id=uuid4(),
        placement="pdp",
        widget_version="1.0.0",
        surface="shopify",
    )
    with pytest.raises(HTTPException) as exc_info:
        await ingest_widget_impression(
            payload=payload,
            widget_session_header=None,
            db=MagicMock(),
        )
    assert exc_info.value.status_code == 401
