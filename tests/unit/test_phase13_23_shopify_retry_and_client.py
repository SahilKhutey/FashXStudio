"""Phase 13.23 regression tests for Shopify Retry-After parsing, JSON shape guard, and retry cap."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from fashx.commerce.shopify.client import ShopifyAPIError, ShopifyGraphQLClient
from fashx.commerce.shopify.retry import execute_with_retry


@pytest.mark.asyncio
async def test_shopify_client_handles_http_date_and_malformed_retry_after_and_list_json() -> None:
    future_hdr = format_datetime(datetime.now(UTC) + timedelta(seconds=12), usegmt=True)
    mode = "http_date"

    async def handler(request: httpx.Request) -> httpx.Response:
        if mode == "http_date":
            return httpx.Response(429, headers={"Retry-After": future_hdr}, request=request)
        if mode == "garbage":
            return httpx.Response(429, headers={"Retry-After": "soonish"}, request=request)
        return httpx.Response(200, json=["unexpected-list"], request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ShopifyGraphQLClient(
            shop_domain="brand-store.myshopify.com",
            access_token="tok",
            http_client=http_client,
        )

        with pytest.raises(ShopifyAPIError) as exc_date:
            await client.execute("{ shop { name } }")
        assert exc_date.value.retryable is True
        assert exc_date.value.retry_after is not None
        assert 0.0 <= exc_date.value.retry_after <= 15.0

        mode = "garbage"
        with pytest.raises(ShopifyAPIError) as exc_bad:
            await client.execute("{ shop { name } }")
        assert exc_bad.value.retryable is True
        assert exc_bad.value.retry_after is None

        mode = "list"
        with pytest.raises(ShopifyAPIError, match="Invalid Shopify response format"):
            await client.execute("{ shop { name } }")


@pytest.mark.asyncio
async def test_execute_with_retry_caps_huge_retry_after_to_maximum_delay() -> None:
    sleeps: list[float] = []
    calls = 0

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    async def op() -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ShopifyAPIError("rate limited", status_code=429, retryable=True, retry_after=3600.0)
        return "ok"

    result = await execute_with_retry(op, max_attempts=3, maximum_delay=30.0, sleep_fn=fake_sleep)
    assert result == "ok"
    assert sleeps == [30.0]
