from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.commerce_integration import (
    CommerceConnectionStatus,
    CommerceIntegration,
    ShopifyWebhookDelivery,
    WebhookDeliveryStatus,
)


class ShopifyWebhookService:
    """Durable, idempotent Shopify webhook inbox and app-lifecycle handler."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.last_accepted_delivery_id: Any = None

    async def get_active_integration(self, shop_domain: str) -> CommerceIntegration | None:
        normalized = shop_domain.strip().lower().rstrip(".")
        return (
            await self.db.execute(
                select(CommerceIntegration).where(
                    CommerceIntegration.shop_domain == normalized,
                    CommerceIntegration.provider == "shopify",
                    CommerceIntegration.status == CommerceConnectionStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()

    async def accept_delivery(
        self,
        *,
        integration: CommerceIntegration,
        topic: str,
        delivery_id: str,
        event_id: str | None,
        raw_body: bytes,
        payload: dict[str, Any],
    ) -> str:
        existing = (
            await self.db.execute(
                select(ShopifyWebhookDelivery).where(
                    ShopifyWebhookDelivery.integration_id == integration.id,
                    ShopifyWebhookDelivery.delivery_id == delivery_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return "DUPLICATE"

        now = datetime.now(UTC)
        delivery = ShopifyWebhookDelivery(
            integration_id=integration.id,
            merchant_id=integration.merchant_id,
            delivery_id=delivery_id,
            event_id=event_id,
            topic=topic,
            shop_domain=integration.shop_domain,
            payload=payload,
            payload_hash=hashlib.sha256(raw_body).hexdigest(),
            status=WebhookDeliveryStatus.RECEIVED.value,
        )
        self.db.add(delivery)
        integration.last_webhook_at = now

        if topic == "app/uninstalled":
            integration.status = CommerceConnectionStatus.DISCONNECTED.value
            delivery.status = WebhookDeliveryStatus.PROCESSED.value
            delivery.processed_at = now

        await self.db.flush()
        self.last_accepted_delivery_id = getattr(delivery, "id", None)
        return "ACCEPTED"
