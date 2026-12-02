from __future__ import annotations

import json
from collections.abc import Coroutine
from typing import Any

import httpx
import pytest

from fashx.commerce.shopify.client import (
    ShopifyAPIError,
    ShopifyGraphQLClient,
    validate_shop_domain,
)
from fashx.commerce.shopify.pagination import fetch_inventory_levels, iter_shopify_products
from fashx.commerce.shopify.retry import execute_with_retry


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


def test_validate_shop_domain_and_error_classification() -> None:
    assert validate_shop_domain("FashX-Dev.myshopify.com.") == "fashx-dev.myshopify.com"
    with pytest.raises(ValueError):
        validate_shop_domain("evil.example.com")

    def _handler_401(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"errors": "unauthorized"})

    client_401 = ShopifyGraphQLClient(
        shop_domain="fashx-dev.myshopify.com",
        access_token="bad-tok",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(_handler_401)),
    )
    with pytest.raises(ShopifyAPIError) as exc_401:
        _run(client_401.execute("{ shop { name } }"))
    assert exc_401.value.status_code == 401
    assert exc_401.value.reauth_required is True
    assert exc_401.value.retryable is False

    def _handler_429(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "2.5"}, json={"errors": "rate limit"})

    client_429 = ShopifyGraphQLClient(
        shop_domain="fashx-dev.myshopify.com",
        access_token="tok",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(_handler_429)),
    )
    with pytest.raises(ShopifyAPIError) as exc_429:
        _run(client_429.execute("{ shop { name } }"))
    assert exc_429.value.retryable is True
    assert exc_429.value.retry_after == 2.5


def test_retry_and_cursor_pagination() -> None:
    attempts = 0
    sleeps: list[float] = []

    async def _sleep(delay: float) -> None:
        sleeps.append(delay)

    async def _flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ShopifyAPIError("rate limit", status_code=429, retryable=True, retry_after=1.5)
        return "ok"

    assert _run(execute_with_retry(_flaky, max_attempts=4, sleep_fn=_sleep)) == "ok"
    assert attempts == 3
    assert len(sleeps) == 2 and all(d >= 1.5 for d in sleeps)

    # Pagination across two pages
    pages = [
        {
            "data": {
                "products": {
                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                    "edges": [{"node": {"id": "p1", "title": "Shirt"}}],
                }
            }
        },
        {
            "data": {
                "products": {
                    "pageInfo": {"hasNextPage": False, "endCursor": "c2"},
                    "edges": [{"node": {"id": "p2", "title": "Kurta"}}],
                }
            }
        },
    ]

    def _page_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        idx = 0 if body["variables"].get("after") is None else 1
        return httpx.Response(200, json=pages[idx])

    client = ShopifyGraphQLClient(
        shop_domain="fashx-dev.myshopify.com",
        access_token="tok",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(_page_handler)),
    )

    async def _collect() -> list[dict[str, Any]]:
        return [item async for item in iter_shopify_products(client, page_size=1)]

    collected = _run(_collect())
    assert [p["id"] for p in collected] == ["p1", "p2"]

    def _inv_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "inventoryItem": {
                        "id": "inv-1",
                        "tracked": True,
                        "inventoryLevels": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "edges": [
                                {"node": {"id": "lvl-1", "quantities": [{"name": "available", "quantity": 7}]}}
                            ],
                        },
                    }
                }
            },
        )

    inv_client = ShopifyGraphQLClient(
        shop_domain="fashx-dev.myshopify.com",
        access_token="tok",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(_inv_handler)),
    )
    inv = _run(fetch_inventory_levels(inv_client, "inv-1"))
    assert inv["tracked"] is True
    assert len(inv["levels"]) == 1
