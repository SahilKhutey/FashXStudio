from __future__ import annotations

from collections.abc import Coroutine
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from fashx.commerce.shopify.deletion import ShopifyDeletionService
from fashx.commerce.shopify.mapper import (
    NormalizedAvailability,
    map_shopify_product,
    normalize_availability,
    parse_money,
    validate_price,
)
from fashx.commerce.shopify.redirect import (
    RedirectDenied,
    create_merchant_redirect,
    validate_merchant_url,
)


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


def test_map_shopify_product_and_price_validation() -> None:
    raw = {
        "id": "gid://shopify/Product/101",
        "title": "FashX Black Kurta",
        "description": "Cotton kurta",
        "vendor": "Indya",
        "productType": "Kurtas",
        "status": "ACTIVE",
        "updatedAt": "2026-11-28T10:00:00Z",
        "onlineStoreUrl": "https://fashx-commerce-dev.myshopify.com/products/black-kurta",
        "images": {
            "edges": [
                {"node": {"url": "https://cdn.shopify.com/kurta.jpg", "altText": "Kurta", "width": 800, "height": 1000}}
            ]
        },
        "variants": {
            "edges": [
                {
                    "node": {
                        "id": "gid://shopify/ProductVariant/201",
                        "title": "M",
                        "sku": None,
                        "price": "1999.00",
                        "compareAtPrice": "2499.00",
                        "availableForSale": True,
                        "inventoryItem": {"id": "gid://shopify/InventoryItem/301", "tracked": True},
                    }
                }
            ]
        },
    }
    mapped = map_shopify_product(raw, source_id="src-1", shop_currency="INR")
    assert mapped["source_product_id"] == "gid://shopify/Product/101"
    assert mapped["brand"] == "Indya"
    assert len(mapped["variants"]) == 1
    assert mapped["variants"][0]["sku"] is None
    assert mapped["variants"][0]["price"] == Decimal("1999.00")
    assert mapped["variants"][0]["currency"] == "INR"

    with pytest.raises(ValueError, match="SHOPIFY_PRODUCT_TITLE_MISSING"):
        map_shopify_product({"id": "gid://shopify/Product/102", "title": "  "}, source_id="src-1")

    assert parse_money("-10.00") is None
    assert validate_price(Decimal("1999.00"), "INR") == (True, None)
    assert validate_price(Decimal("1999.00"), "inr") == (False, "CURRENCY_INVALID")
    assert validate_price(None, "INR") == (False, "PRICE_MISSING")


def test_normalize_availability_distinguishes_untracked_from_zero_stock() -> None:
    assert (
        normalize_availability(
            tracked=False,
            available_quantity=0,
            product_active=True,
            freshness_ok=True,
        )
        == NormalizedAvailability.UNKNOWN
    )
    assert (
        normalize_availability(
            tracked=True,
            available_quantity=0,
            product_active=True,
            freshness_ok=True,
        )
        == NormalizedAvailability.OUT_OF_STOCK
    )
    assert (
        normalize_availability(
            tracked=True,
            available_quantity=5,
            product_active=False,
            freshness_ok=True,
        )
        == NormalizedAvailability.DELISTED
    )
    assert (
        normalize_availability(
            tracked=True,
            available_quantity=5,
            product_active=True,
            freshness_ok=False,
        )
        == NormalizedAvailability.STALE
    )


def test_deletion_service_and_redirect_validation() -> None:
    calls: list[str] = []

    class _Listings:
        async def deactivate_listing(
            self, *, source_id: str, source_product_id: str, removed_at: datetime, reason: str
        ) -> None:
            calls.append(f"listing:{source_id}:{source_product_id}:{reason}")

        async def deactivate_variants(self, *, source_id: str, source_product_id: str) -> None:
            calls.append(f"variants:{source_id}:{source_product_id}")

    class _Cache:
        async def invalidate_product(self, *, source_id: str, source_product_id: str) -> None:
            calls.append(f"cache:{source_id}:{source_product_id}")

    class _Auth:
        async def assert_source_active(self, *, merchant_id: str, source_id: str) -> None:
            calls.append(f"auth:{merchant_id}:{source_id}")

    _run(
        ShopifyDeletionService(_Listings(), _Cache(), _Auth()).product_deleted(
            merchant_id="m-1",
            source_id="src-1",
            source_product_id="prod-1",
        )
    )
    assert calls == [
        "auth:m-1:src-1",
        "listing:src-1:prod-1:SHOPIFY_PRODUCT_DELETED",
        "variants:src-1:prod-1",
        "cache:src-1:prod-1",
    ]

    assert (
        validate_merchant_url(
            "https://fashx-commerce-dev.myshopify.com/products/kurta",
            approved_host="fashx-commerce-dev.myshopify.com",
        )
        == "https://fashx-commerce-dev.myshopify.com/products/kurta"
    )
    for bad in (
        "http://fashx-commerce-dev.myshopify.com/products/kurta",
        "https://evil.example.com/products/kurta",
        "https://user:pass@fashx-commerce-dev.myshopify.com/products/kurta",
        "https://fashx-commerce-dev.myshopify.com:8443/products/kurta",
    ):
        with pytest.raises(RedirectDenied):
            validate_merchant_url(bad, approved_host="fashx-commerce-dev.myshopify.com")

    handoffs: list[str] = []

    class _Offers:
        async def get_active_offer(self, *, offer_id: str) -> Any:
            return SimpleNamespace(
                id=offer_id,
                merchant_id="m-1",
                source_id="src-1",
                merchant_product_id="mp-1",
                product_url="https://fashx-commerce-dev.myshopify.com/products/kurta",
                verified_merchant_host="fashx-commerce-dev.myshopify.com",
            )

    class _Perms:
        async def assert_allowed(self, **_kwargs: Any) -> None:
            return None

    class _Events:
        async def record_handoff(self, *, offer_id: str, **_kwargs: Any) -> None:
            handoffs.append(offer_id)

    dest = _run(
        create_merchant_redirect(
            offer_id="offer-1",
            authenticated_user_id="user-1",
            offer_repository=_Offers(),
            permission_service=_Perms(),
            event_service=_Events(),
        )
    )
    assert dest == "https://fashx-commerce-dev.myshopify.com/products/kurta"
    assert handoffs == ["offer-1"]
