from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol


class MerchantListingRepository(Protocol):
    async def deactivate_listing(
        self,
        *,
        source_id: str,
        source_product_id: str,
        removed_at: datetime,
        reason: str,
    ) -> None: ...

    async def deactivate_variants(
        self,
        *,
        source_id: str,
        source_product_id: str,
    ) -> None: ...


class ShopifyDeletionService:
    """Propagates Shopify product removals as merchant listing tombstones without touching shared garments."""

    def __init__(
        self,
        listings: MerchantListingRepository,
        cache_invalidator: Any,
        authorization_service: Any,
    ) -> None:
        self.listings = listings
        self.cache_invalidator = cache_invalidator
        self.authorization_service = authorization_service

    async def product_deleted(
        self,
        *,
        merchant_id: str,
        source_id: str,
        source_product_id: str,
    ) -> None:
        await self.authorization_service.assert_source_active(
            merchant_id=merchant_id,
            source_id=source_id,
        )
        now = datetime.now(UTC)
        await self.listings.deactivate_listing(
            source_id=source_id,
            source_product_id=source_product_id,
            removed_at=now,
            reason="SHOPIFY_PRODUCT_DELETED",
        )
        await self.listings.deactivate_variants(
            source_id=source_id,
            source_product_id=source_product_id,
        )
        await self.cache_invalidator.invalidate_product(
            source_id=source_id,
            source_product_id=source_product_id,
        )
