from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from .client import ShopifyGraphQLClient
from .graphql import INVENTORY_LEVELS_QUERY, PRODUCTS_QUERY


async def iter_shopify_products(
    client: ShopifyGraphQLClient,
    *,
    page_size: int = 100,
) -> AsyncIterator[dict[str, Any]]:
    cursor: str | None = None
    while True:
        response = await client.execute(
            PRODUCTS_QUERY,
            {"first": page_size, "after": cursor},
        )
        connection = response.data["products"]
        for edge in connection["edges"]:
            yield edge["node"]
        page_info = connection["pageInfo"]
        if not page_info["hasNextPage"]:
            break
        next_cursor = page_info["endCursor"]
        if not next_cursor or next_cursor == cursor:
            raise RuntimeError("Shopify pagination cursor did not advance")
        cursor = next_cursor


async def fetch_inventory_levels(
    client: ShopifyGraphQLClient,
    inventory_item_id: str,
) -> dict[str, Any]:
    """Fetch paginated location-aware inventory levels for a Shopify inventoryItem."""
    cursor: str | None = None
    all_edges: list[dict[str, Any]] = []
    tracked = False
    while True:
        response = await client.execute(
            INVENTORY_LEVELS_QUERY,
            {"inventoryItemId": inventory_item_id, "after": cursor},
        )
        item = response.data["inventoryItem"]
        tracked = bool(item.get("tracked", False))
        levels = item.get("inventoryLevels") or {}
        all_edges.extend(levels.get("edges", []))
        page_info = levels.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        next_cursor = page_info.get("endCursor")
        if not next_cursor or next_cursor == cursor:
            raise RuntimeError("Shopify inventory pagination cursor did not advance")
        cursor = next_cursor

    return {
        "id": inventory_item_id,
        "tracked": tracked,
        "levels": [edge["node"] for edge in all_edges],
    }
