from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from .client import ShopifyGraphQLClient
from .graphql import INVENTORY_LEVELS_QUERY, PRODUCTS_QUERY


async def iter_shopify_products(
    client: ShopifyGraphQLClient,
    *,
    page_size: int = 100,
    max_pages: int = 500,
) -> AsyncIterator[dict[str, Any]]:
    cursor: str | None = None
    seen_cursors: set[str] = set()
    for _ in range(max_pages):
        response = await client.execute(
            PRODUCTS_QUERY,
            {"first": page_size, "after": cursor},
        )
        connection = response.data.get("products") or {}
        for edge in connection.get("edges") or []:
            node = edge.get("node") if isinstance(edge, dict) else None
            if node is not None:
                yield node
        page_info = connection.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            return
        next_cursor = page_info.get("endCursor")
        if not next_cursor or next_cursor == cursor or next_cursor in seen_cursors:
            raise RuntimeError("Shopify pagination cursor did not advance")
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    raise RuntimeError(f"Shopify pagination exceeded maximum page limit ({max_pages})")


async def fetch_inventory_levels(
    client: ShopifyGraphQLClient,
    inventory_item_id: str,
    *,
    max_pages: int = 200,
) -> dict[str, Any]:
    """Fetch paginated location-aware inventory levels for a Shopify inventoryItem."""
    cursor: str | None = None
    seen_cursors: set[str] = set()
    all_edges: list[dict[str, Any]] = []
    tracked = False
    for _ in range(max_pages):
        response = await client.execute(
            INVENTORY_LEVELS_QUERY,
            {"inventoryItemId": inventory_item_id, "after": cursor},
        )
        item = response.data.get("inventoryItem") or {}
        tracked = bool(item.get("tracked", False))
        levels = item.get("inventoryLevels") or {}
        all_edges.extend(levels.get("edges") or [])
        page_info = levels.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            return {
                "id": inventory_item_id,
                "tracked": tracked,
                "levels": [
                    edge["node"]
                    for edge in all_edges
                    if isinstance(edge, dict) and edge.get("node") is not None
                ],
            }
        next_cursor = page_info.get("endCursor")
        if not next_cursor or next_cursor == cursor or next_cursor in seen_cursors:
            raise RuntimeError("Shopify inventory pagination cursor did not advance")
        seen_cursors.add(next_cursor)
        cursor = next_cursor

    raise RuntimeError(f"Shopify inventory pagination exceeded maximum page limit ({max_pages})")
