"""Asynchronous Shopify webhook processor updating catalog offers and availability."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from database.models.catalog import CatalogSource, MerchantOffer, MerchantProduct
from database.models.commerce_integration import (
    CommerceIntegration,
    ShopifyWebhookDelivery,
    WebhookDeliveryStatus,
)
from fashx.catalog.acquisition.contract import AcquisitionBatch
from fashx.catalog.acquisition.pipeline import AcquisitionPipeline
from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.commerce.shopify.mapper import shopify_webhook_product_to_source_product

logger = logging.getLogger(__name__)


def _product_id_candidates(payload: dict) -> list[str]:
    candidates: list[str] = []
    if payload.get("admin_graphql_api_id"):
        candidates.append(str(payload["admin_graphql_api_id"]))
    if payload.get("id") is not None:
        raw_num = str(payload["id"]).strip()
        if raw_num:
            candidates.append(raw_num)
            if not raw_num.startswith("gid://"):
                candidates.append(f"gid://shopify/Product/{raw_num}")
    return list(dict.fromkeys(candidates))


async def _resolve_shopify_source(
    session: AsyncSession,
    delivery: ShopifyWebhookDelivery,
) -> CatalogSource | None:
    integration = await session.get(CommerceIntegration, delivery.integration_id)
    if integration is not None and integration.source_id is not None:
        src = await session.get(CatalogSource, integration.source_id)
        if src is not None:
            return src
    return await session.scalar(
        select(CatalogSource).where(
            CatalogSource.merchant_id == delivery.merchant_id,
            CatalogSource.status == "cleared",
            CatalogSource.rights_display.is_(True),
        )
    )


async def process_webhook_delivery(
    session_factory: async_sessionmaker[AsyncSession],
    delivery_id: UUID,
) -> str:
    """Process one ShopifyWebhookDelivery row idempotently."""
    async with session_factory() as session:
        delivery = await session.get(ShopifyWebhookDelivery, delivery_id)
        if delivery is None:
            return "NOT_FOUND"
        if delivery.status in (
            WebhookDeliveryStatus.PROCESSED.value,
            WebhookDeliveryStatus.IGNORED.value,
        ):
            return delivery.status

        delivery.status = WebhookDeliveryStatus.PROCESSING.value
        await session.commit()

        topic = delivery.topic
        payload = dict(delivery.payload or {})
        merchant_id = delivery.merchant_id
        shop_domain = delivery.shop_domain
        source = await _resolve_shopify_source(session, delivery)
        source_slug = source.slug if source is not None else None
        source_cleared = (
            source is not None and source.status == "cleared" and bool(source.rights_display)
        )

    now = datetime.now(UTC)
    final_status = WebhookDeliveryStatus.PROCESSED.value
    failure_code: str | None = None

    try:
        if topic in ("products/create", "products/update"):
            if not source_cleared or source_slug is None:
                final_status = WebhookDeliveryStatus.IGNORED.value
                failure_code = "NO_CLEARED_SOURCE"
            else:
                item = shopify_webhook_product_to_source_product(
                    payload,
                    source_slug=source_slug,
                    shop_domain=shop_domain,
                )
                pipeline = AcquisitionPipeline(CatalogUnitOfWork(session_factory))
                report = await pipeline.process_batch(
                    AcquisitionBatch(source_slug=source_slug, products=[item], has_more=False),
                    apply=True,
                    correlation_id=str(delivery_id),
                )
                if not report.success and report.rejected > 0:
                    failure_code = next(iter(report.rejection_reasons.keys()), "REJECTED")[:64]

        elif topic == "products/delete":
            id_candidates = _product_id_candidates(payload)
            if not id_candidates:
                final_status = WebhookDeliveryStatus.IGNORED.value
                failure_code = "MISSING_PRODUCT_ID"
            else:
                async with session_factory() as session:
                    await session.execute(
                        update(MerchantProduct)
                        .where(
                            MerchantProduct.merchant_id == merchant_id,
                            MerchantProduct.source_product_id.in_(id_candidates),
                        )
                        .values(status="inactive", last_ingested_at=now)
                    )
                    await session.execute(
                        update(MerchantOffer)
                        .where(
                            MerchantOffer.merchant_id == merchant_id,
                            MerchantOffer.source_product_id.in_(id_candidates),
                        )
                        .values(
                            in_stock=False,
                            status="DELISTED",
                            availability="DELISTED",
                            sync_status="DELETED",
                            takedown_status="MERCHANT_REMOVED",
                            last_synced_at=now,
                        )
                    )
                    await session.commit()

        elif topic == "inventory_levels/update":
            available = payload.get("available")
            id_candidates = _product_id_candidates(payload)
            if payload.get("product_id") is not None:
                raw_pid = str(payload["product_id"]).strip()
                id_candidates.extend([raw_pid, f"gid://shopify/Product/{raw_pid}"])
            if id_candidates and available is not None:
                in_stock = int(available) > 0
                async with session_factory() as session:
                    await session.execute(
                        update(MerchantOffer)
                        .where(
                            MerchantOffer.merchant_id == merchant_id,
                            MerchantOffer.source_product_id.in_(id_candidates),
                            MerchantOffer.takedown_status == "NONE",
                            MerchantOffer.status != "DELISTED",
                        )
                        .values(
                            in_stock=in_stock,
                            status="ACTIVE" if in_stock else "OUT_OF_STOCK",
                            availability="IN_STOCK" if in_stock else "OUT_OF_STOCK",
                            last_availability_verified_at=now,
                            last_synced_at=now,
                        )
                    )
                    await session.commit()
        elif topic == "app/uninstalled":
            final_status = WebhookDeliveryStatus.PROCESSED.value
        elif topic == "app/scopes_update":
            current_scopes = payload.get("current")
            if isinstance(current_scopes, list):
                normalized_scopes = sorted(
                    {str(s).strip() for s in current_scopes if isinstance(s, str) and s.strip()}
                )
                async with session_factory() as session:
                    rec_delivery = await session.get(ShopifyWebhookDelivery, delivery_id)
                    if rec_delivery is not None:
                        integration = await session.get(
                            CommerceIntegration, rec_delivery.integration_id
                        )
                        if integration is not None:
                            integration.granted_scopes = normalized_scopes
                            await session.commit()
            final_status = WebhookDeliveryStatus.PROCESSED.value
        else:
            final_status = WebhookDeliveryStatus.IGNORED.value
            failure_code = "UNHANDLED_TOPIC"

    except Exception as exc:
        logger.warning("Failed processing Shopify webhook delivery %s (%s): %s", delivery_id, topic, exc)
        final_status = WebhookDeliveryStatus.RETRY_PENDING.value
        failure_code = type(exc).__name__[:64]

    async with session_factory() as session:
        rec = await session.get(ShopifyWebhookDelivery, delivery_id)
        if rec is not None:
            rec.status = final_status
            rec.failure_code = failure_code
            if final_status in (
                WebhookDeliveryStatus.PROCESSED.value,
                WebhookDeliveryStatus.IGNORED.value,
            ):
                rec.processed_at = now
            await session.commit()

    return final_status


async def process_pending_webhooks(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    limit: int = 50,
) -> dict[str, int]:
    """Sweep and process pending ShopifyWebhookDelivery records."""
    pending_ids: list[UUID] = []
    async with session_factory() as session:
        rows = (
            await session.scalars(
                select(ShopifyWebhookDelivery)
                .where(
                    ShopifyWebhookDelivery.status.in_(
                        [
                            WebhookDeliveryStatus.RECEIVED.value,
                            WebhookDeliveryStatus.QUEUED.value,
                            WebhookDeliveryStatus.RETRY_PENDING.value,
                        ]
                    )
                )
                .order_by(ShopifyWebhookDelivery.received_at)
                .limit(limit)
            )
        ).all()
        pending_ids = [r.id for r in rows]

    counts = {"processed": 0, "ignored": 0, "retry_pending": 0}
    for did in pending_ids:
        outcome = await process_webhook_delivery(session_factory, did)
        if outcome == WebhookDeliveryStatus.PROCESSED.value:
            counts["processed"] += 1
        elif outcome == WebhookDeliveryStatus.IGNORED.value:
            counts["ignored"] += 1
        elif outcome == WebhookDeliveryStatus.RETRY_PENDING.value:
            counts["retry_pending"] += 1
    return counts
