"""Phase 13.24 regression tests for Shopify cursor cycle guards and mapper safety."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from fashx.commerce.shopify.client import ShopifyResponse
from fashx.commerce.shopify.mapper import (
    map_shopify_product,
    shopify_mapped_to_source_product,
    shopify_webhook_product_to_source_product,
)
from fashx.commerce.shopify.pagination import fetch_inventory_levels, iter_shopify_products


@pytest.mark.asyncio
async def test_iter_shopify_products_detects_ab_cursor_cycle_and_missing_connection() -> None:
    client = AsyncMock()
    client.execute.side_effect = [
        ShopifyResponse(
            data={
                "products": {
                    "edges": [{"node": {"id": "p1"}}],
                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                }
            }
        ),
        ShopifyResponse(
            data={
                "products": {
                    "edges": [{"node": {"id": "p2"}}],
                    "pageInfo": {"hasNextPage": True, "endCursor": "c2"},
                }
            }
        ),
        ShopifyResponse(
            data={
                "products": {
                    "edges": [{"node": {"id": "p3"}}],
                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                }
            }
        ),
    ]

    seen: list[str] = []
    with pytest.raises(RuntimeError, match="cursor did not advance"):
        async for p in iter_shopify_products(client):
            seen.append(p["id"])
    assert seen == ["p1", "p2", "p3"]

    inv_client = AsyncMock()
    inv_client.execute.return_value = ShopifyResponse(data={})
    res = await fetch_inventory_levels(inv_client, "gid://shopify/InventoryItem/1")
    assert res == {"id": "gid://shopify/InventoryItem/1", "tracked": False, "levels": []}


def test_mapper_skips_missing_image_url_sanitizes_product_url_and_bad_qty() -> None:
    mapped = map_shopify_product(
        {
            "id": "gid://shopify/Product/1",
            "title": "Silk Kurta",
            "handle": "silk kurta?x=1",
            "onlineStoreUrl": "javascript:alert(1)",
            "variants": {"edges": [{"node": {"id": "v1", "price": "1999.00", "availableForSale": True}}]},
            "images": {"edges": [{"node": {}}, {"node": {"url": "https://cdn.example/img.jpg"}}]},
        },
        source_id="s1",
        shop_currency="INR",
    )
    assert len(mapped["images"]) == 1
    assert mapped["images"][0]["source_image_url"] == "https://cdn.example/img.jpg"

    sp = shopify_mapped_to_source_product(
        mapped,
        source_slug="shop",
        shop_domain="brand.myshopify.com",
    )
    assert sp.product_url == "https://brand.myshopify.com/products/silk%20kurta%3Fx%3D1"

    wh = shopify_webhook_product_to_source_product(
        {
            "id": 99,
            "title": "Linen Pant",
            "handle": "linen-pant",
            "variants": [
                {
                    "id": 1,
                    "title": "M",
                    "price": "1299.00",
                    "inventory_management": "shopify",
                    "inventory_quantity": "not-a-number",
                }
            ],
        },
        source_slug="shop",
        shop_domain="brand.myshopify.com",
    )
    assert wh.in_stock is False
