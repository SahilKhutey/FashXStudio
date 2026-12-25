from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from fashx.commerce.shopify.config import settings as shopify_settings
from fashx.commerce.shopify.webhook_service import ShopifyWebhookService
from fashx.commerce.shopify.webhooks import ALLOWED_SHOPIFY_TOPICS, verify_shopify_webhook
from fashx.core.database import get_db_session

router = APIRouter(prefix="/webhooks/shopify", tags=["Shopify Webhooks"])

MAX_WEBHOOK_BYTES = 1024 * 1024


async def _handle_shopify_webhook(
    request: Request,
    *,
    expected_topics: frozenset[str],
    x_shopify_hmac_sha256: str | None,
    x_shopify_shop_domain: str | None,
    x_shopify_topic: str | None,
    x_shopify_webhook_id: str | None,
    x_shopify_event_id: str | None,
    db: AsyncSession,
) -> Response:
    raw_body = await request.body()
    if len(raw_body) > MAX_WEBHOOK_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="WEBHOOK_PAYLOAD_TOO_LARGE",
        )

    secret = shopify_settings.client_secret or ""
    if not verify_shopify_webhook(
        raw_body=raw_body,
        supplied_hmac=x_shopify_hmac_sha256,
        client_secret=secret,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="INVALID_WEBHOOK_SIGNATURE",
        )

    if not x_shopify_shop_domain or not x_shopify_topic or not x_shopify_webhook_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MISSING_WEBHOOK_METADATA",
        )

    if x_shopify_topic not in ALLOWED_SHOPIFY_TOPICS or x_shopify_topic not in expected_topics:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="UNSUPPORTED_WEBHOOK_TOPIC",
        )

    try:
        payload: dict[str, Any] = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="INVALID_WEBHOOK_JSON",
        ) from exc

    svc = ShopifyWebhookService(db)
    integration = await svc.get_active_integration(x_shopify_shop_domain)
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SHOP_INTEGRATION_NOT_FOUND",
        )

    outcome = await svc.accept_delivery(
        integration=integration,
        topic=x_shopify_topic,
        delivery_id=x_shopify_webhook_id,
        event_id=x_shopify_event_id,
        raw_body=raw_body,
        payload=payload,
    )
    await db.commit()
    if (
        outcome == "ACCEPTED"
        and svc.last_accepted_delivery_id is not None
        and x_shopify_topic
        in ("products/create", "products/update", "products/delete", "inventory_levels/update")
    ):
        from fashx.catalog.acquisition.automation_service import enqueue_shopify_webhook_delivery

        enqueue_shopify_webhook_delivery(svc.last_accepted_delivery_id)
    return Response(status_code=status.HTTP_200_OK)


@router.post("/products")
async def receive_product_webhook(
    request: Request,
    x_shopify_hmac_sha256: str | None = Header(default=None),
    x_shopify_shop_domain: str | None = Header(default=None),
    x_shopify_topic: str | None = Header(default=None),
    x_shopify_webhook_id: str | None = Header(default=None),
    x_shopify_event_id: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    return await _handle_shopify_webhook(
        request,
        expected_topics=frozenset({"products/create", "products/update", "products/delete"}),
        x_shopify_hmac_sha256=x_shopify_hmac_sha256,
        x_shopify_shop_domain=x_shopify_shop_domain,
        x_shopify_topic=x_shopify_topic,
        x_shopify_webhook_id=x_shopify_webhook_id,
        x_shopify_event_id=x_shopify_event_id,
        db=db,
    )


@router.post("/stock-levels")
async def receive_inventory_webhook(
    request: Request,
    x_shopify_hmac_sha256: str | None = Header(default=None),
    x_shopify_shop_domain: str | None = Header(default=None),
    x_shopify_topic: str | None = Header(default=None),
    x_shopify_webhook_id: str | None = Header(default=None),
    x_shopify_event_id: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    return await _handle_shopify_webhook(
        request,
        expected_topics=frozenset({"inventory_levels/update"}),
        x_shopify_hmac_sha256=x_shopify_hmac_sha256,
        x_shopify_shop_domain=x_shopify_shop_domain,
        x_shopify_topic=x_shopify_topic,
        x_shopify_webhook_id=x_shopify_webhook_id,
        x_shopify_event_id=x_shopify_event_id,
        db=db,
    )


@router.post("/app")
async def receive_app_webhook(
    request: Request,
    x_shopify_hmac_sha256: str | None = Header(default=None),
    x_shopify_shop_domain: str | None = Header(default=None),
    x_shopify_topic: str | None = Header(default=None),
    x_shopify_webhook_id: str | None = Header(default=None),
    x_shopify_event_id: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    return await _handle_shopify_webhook(
        request,
        expected_topics=frozenset({"app/uninstalled", "app/scopes_update"}),
        x_shopify_hmac_sha256=x_shopify_hmac_sha256,
        x_shopify_shop_domain=x_shopify_shop_domain,
        x_shopify_topic=x_shopify_topic,
        x_shopify_webhook_id=x_shopify_webhook_id,
        x_shopify_event_id=x_shopify_event_id,
        db=db,
    )
