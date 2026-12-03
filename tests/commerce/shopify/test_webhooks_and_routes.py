from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Coroutine
from typing import Any
from uuid import uuid4

from database.models.commerce_integration import (
    CommerceConnectionStatus,
    CommerceIntegration,
    ShopifyWebhookDelivery,
)
from fashx.commerce.shopify.webhook_service import ShopifyWebhookService
from fashx.commerce.shopify.webhooks import verify_shopify_webhook
from fashx.main import create_app


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, scalar: Any = None) -> None:
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar


class _FakeDB:
    def __init__(self, scalars: list[Any]) -> None:
        self._scalars = list(scalars)
        self.added: list[Any] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return _Result(self._scalars.pop(0))


def test_shopify_webhook_hmac_verification() -> None:
    secret = "shpss_test_secret"
    raw_body = b'{"id": 12345, "title": "FashX Kurta"}'
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    valid_hmac = base64.b64encode(digest).decode("ascii")

    assert verify_shopify_webhook(raw_body=raw_body, supplied_hmac=valid_hmac, client_secret=secret)
    assert not verify_shopify_webhook(
        raw_body=b'{"id": 12345, "title": "Tampered"}',
        supplied_hmac=valid_hmac,
        client_secret=secret,
    )
    assert not verify_shopify_webhook(raw_body=raw_body, supplied_hmac=None, client_secret=secret)


def test_webhook_deduplication_and_uninstall_lifecycle() -> None:
    integration = CommerceIntegration(
        id=uuid4(),
        merchant_id=uuid4(),
        provider="shopify",
        shop_domain="fashx-dev.myshopify.com",
        status=CommerceConnectionStatus.ACTIVE.value,
        secret_ref="/fashx/dev/merchants/m/shopify-access-token",
    )

    # First delivery is accepted
    db_first = _FakeDB([None])
    res_first = _run(
        ShopifyWebhookService(db_first).accept_delivery(  # type: ignore[arg-type]
            integration=integration,
            topic="products/update",
            delivery_id="deliv-001",
            event_id="evt-001",
            raw_body=b"{}",
            payload={},
        )
    )
    assert res_first == "ACCEPTED"
    assert any(isinstance(x, ShopifyWebhookDelivery) for x in db_first.added)

    # Duplicate delivery_id returns DUPLICATE without adding second row
    existing = ShopifyWebhookDelivery(
        id=uuid4(),
        integration_id=integration.id,
        merchant_id=integration.merchant_id,
        delivery_id="deliv-001",
        topic="products/update",
        shop_domain=integration.shop_domain,
        payload={},
        payload_hash="h",
    )
    db_dup = _FakeDB([existing])
    res_dup = _run(
        ShopifyWebhookService(db_dup).accept_delivery(  # type: ignore[arg-type]
            integration=integration,
            topic="products/update",
            delivery_id="deliv-001",
            event_id="evt-001",
            raw_body=b"{}",
            payload={},
        )
    )
    assert res_dup == "DUPLICATE"
    assert db_dup.added == []

    # app/uninstalled disconnects integration
    db_uninst = _FakeDB([None])
    res_uninst = _run(
        ShopifyWebhookService(db_uninst).accept_delivery(  # type: ignore[arg-type]
            integration=integration,
            topic="app/uninstalled",
            delivery_id="deliv-002",
            event_id="evt-002",
            raw_body=b"{}",
            payload={},
        )
    )
    assert res_uninst == "ACCEPTED"
    assert integration.status == CommerceConnectionStatus.DISCONNECTED.value


def test_commerce_and_webhook_routes_are_mounted() -> None:
    paths = set(create_app().openapi()["paths"].keys())
    for expected in (
        "/api/v1/merchant/commerce/connections",
        "/api/v1/merchant/commerce/shopify/connect",
        "/api/v1/merchant/commerce/shopify/status",
        "/api/v1/merchant/commerce/shopify/sync",
        "/api/v1/merchant/commerce/shopify/connection",
        "/api/v1/webhooks/shopify/products",
        "/api/v1/webhooks/shopify/stock-levels",
        "/api/v1/webhooks/shopify/app",
    ):
        assert expected in paths
