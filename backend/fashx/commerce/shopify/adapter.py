from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from fashx.catalog.acquisition.contract import AcquisitionBatch

from .client import ShopifyGraphQLClient
from .mapper import map_shopify_product, shopify_mapped_to_source_product
from .pagination import iter_shopify_products


class ShopifyCatalogAdapter:
    """Adapts Shopify Admin GraphQL products into the FashX catalog acquisition pipeline."""

    def __init__(
        self,
        client: ShopifyGraphQLClient,
        *,
        source_id: str,
        source_slug: str | None = None,
        shop_domain: str | None = None,
        shop_currency: str | None = None,
    ) -> None:
        self.client = client
        self.source_id = source_id
        self.source_slug = source_slug or source_id
        self.shop_domain = shop_domain or client.shop_domain
        self.shop_currency = shop_currency

    async def iter_products(self, *, page_size: int = 100) -> AsyncIterator[dict[str, Any]]:
        async for raw_product in iter_shopify_products(self.client, page_size=page_size):
            yield map_shopify_product(
                raw_product,
                source_id=self.source_id,
                shop_currency=self.shop_currency,
            )

    async def fetch_batch(
        self,
        cursor: str | None = None,
        limit: int = 100,
    ) -> AcquisitionBatch:
        """Fetch Shopify products formatted as a canonical AcquisitionBatch."""
        products = [
            shopify_mapped_to_source_product(
                mapped,
                source_slug=self.source_slug,
                shop_domain=self.shop_domain,
                currency=self.shop_currency or "INR",
            )
            async for mapped in self.iter_products(page_size=limit)
        ]
        return AcquisitionBatch(
            source_slug=self.source_slug,
            products=products,
            cursor=None,
            has_more=False,
            total_found=len(products),
        )

    async def sync_into_pipeline(
        self,
        *,
        acquisition_pipeline: Any,
        ingestion_run_id: str,
        page_size: int = 100,
        apply: bool = True,
    ) -> dict[str, Any]:
        counts: dict[str, Any] = {
            "fetched": 0,
            "accepted": 0,
            "rejected": 0,
            "failed": 0,
            "complete_scan": False,
        }
        batch_items: list[Any] = []
        use_batch_api = hasattr(acquisition_pipeline, "process_batch")

        async for product in self.iter_products(page_size=page_size):
            counts["fetched"] += 1
            if use_batch_api:
                batch_items.append(
                    shopify_mapped_to_source_product(
                        product,
                        source_slug=self.source_slug,
                        shop_domain=self.shop_domain,
                        currency=self.shop_currency or "INR",
                    )
                )
                if len(batch_items) >= page_size:
                    report = await acquisition_pipeline.process_batch(
                        AcquisitionBatch(
                            source_slug=self.source_slug,
                            products=batch_items,
                            has_more=True,
                        ),
                        apply=apply,
                        correlation_id=ingestion_run_id,
                    )
                    counts["accepted"] += report.inserted + report.updated
                    counts["rejected"] += report.rejected
                    if not report.success:
                        counts["failed"] += 1
                    batch_items = []
                continue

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

        if use_batch_api and batch_items:
            report = await acquisition_pipeline.process_batch(
                AcquisitionBatch(
                    source_slug=self.source_slug,
                    products=batch_items,
                    has_more=False,
                ),
                apply=apply,
                correlation_id=ingestion_run_id,
            )
            counts["accepted"] += report.inserted + report.updated
            counts["rejected"] += report.rejected
            if not report.success:
                counts["failed"] += 1

        counts["complete_scan"] = True
        return counts
