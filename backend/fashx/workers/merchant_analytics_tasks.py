from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from fashx.analytics.merchant.aggregation import recompute_daily_aggregate
from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.event_writer import insert_merchant_event


async def process_merchant_analytics_outbox(
    *,
    session: AsyncSession,
    outbox_repository: Any,
    batch_size: int = 100,
) -> dict[str, int]:
    """Deliver durable outbox messages into merchant_analytics_events idempotently."""
    messages = await outbox_repository.claim_batch(
        event_types=[
            "merchant.tryon.started",
            "merchant.tryon.completed",
            "merchant.tryon.failed",
            "merchant.redirected",
            "merchant.product.saved",
        ],
        limit=batch_size,
    )
    processed = 0
    failed = 0

    topic_map = {
        "merchant.tryon.started": (
            MerchantEventName.TRYON_STARTED,
            MerchantEventSource.TRYON_LIFECYCLE.value,
        ),
        "merchant.tryon.completed": (
            MerchantEventName.TRYON_COMPLETED,
            MerchantEventSource.TRYON_LIFECYCLE.value,
        ),
        "merchant.tryon.failed": (
            MerchantEventName.TRYON_FAILED,
            MerchantEventSource.TRYON_LIFECYCLE.value,
        ),
        "merchant.redirected": (
            MerchantEventName.MERCHANT_REDIRECTED,
            MerchantEventSource.REDIRECT_SERVICE.value,
        ),
        "merchant.product.saved": (
            MerchantEventName.PRODUCT_SAVED,
            MerchantEventSource.WARDROBE_SERVICE.value,
        ),
    }

    for msg in messages:
        try:
            event_name, source = topic_map[msg.event_type]
            payload = msg.payload
            await insert_merchant_event(
                session,
                tenant_id=UUID(str(payload["tenant_id"])),
                event_id=UUID(str(payload["event_id"])),
                event_name=event_name,
                occurred_at=datetime.fromisoformat(str(payload["occurred_at"])),
                source=source,
                merchant_product_id=(
                    UUID(str(payload["merchant_product_id"]))
                    if payload.get("merchant_product_id")
                    else None
                ),
                merchant_offer_id=(
                    UUID(str(payload["merchant_offer_id"]))
                    if payload.get("merchant_offer_id")
                    else None
                ),
                tryon_job_id=(
                    UUID(str(payload["tryon_job_id"])) if payload.get("tryon_job_id") else None
                ),
                redirect_id=(
                    UUID(str(payload["redirect_id"])) if payload.get("redirect_id") else None
                ),
                save_operation_id=(
                    UUID(str(payload["save_operation_id"]))
                    if payload.get("save_operation_id")
                    else None
                ),
                properties=payload.get("properties") or {},
            )
            await outbox_repository.mark_processed(msg.id)
            processed += 1
        except Exception:
            await outbox_repository.mark_retry_or_dead_letter(msg.id)
            failed += 1

    return {"processed": processed, "failed": failed}


async def recompute_recent_merchant_days(
    *,
    session: AsyncSession,
    tenant_id: UUID,
    lookback_days: int = 3,
) -> list[date]:
    today = datetime.now(UTC).date()
    updated_dates: list[date] = []
    for offset in range(max(1, lookback_days)):
        target_day = today - timedelta(days=offset)
        await recompute_daily_aggregate(
            session,
            tenant_id=tenant_id,
            metric_date=target_day,
        )
        updated_dates.append(target_day)
    return updated_dates
