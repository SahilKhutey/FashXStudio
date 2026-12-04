from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from .client import ShopifyGraphQLClient
from .mapper import map_shopify_product
from .pagination import iter_shopify_products


class ShopifyCatalogAdapter:
    """Adapts Shopify Admin GraphQL products into the FashX catalog acquisition pipeline."""

    def __init__(
        self,
        client: ShopifyGraphQLClient,
        *,
        source_id: str,
        shop_currency: str | None = None,
    ) -> None:
        self.client = client
        self.source_id = source_id
        self.shop_currency = shop_currency

    async def iter_products(self, *, page_size: int = 100) -> AsyncIterator[dict[str, Any]]:
        async for raw_product in iter_shopify_products(self.client, page_size=page_size):
            yield map_shopify_product(
                raw_product,
                source_id=self.source_id,
                shop_currency=self.shop_currency,
            )

    async def sync_into_pipeline(
        self,
        *,
        acquisition_pipeline: Any,
        ingestion_run_id: str,
        page_size: int = 100,
    ) -> dict[str, Any]:
        counts: dict[str, Any] = {
            "fetched": 0,
            "accepted": 0,
            "rejected": 0,
            "failed": 0,
            "complete_scan": False,
        }
        async for product in self.iter_products(page_size=page_size):
            counts["fetched"] += 1
            try:
                result = await acquisition_pipeline.ingest(
                    product,
                    ingestion_run_id=ingestion_run_id,
                )
                if getattr(result, "accepted", False):
                    counts["accepted"] += 1
                else:
                    counts["rejected"] += 1
            except Exception:
                counts["failed"] += 1
                raise

        counts["complete_scan"] = True
        return counts
