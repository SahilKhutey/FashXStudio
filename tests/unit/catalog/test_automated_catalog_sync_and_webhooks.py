"""Automated catalog sync, schedule dispatch, Shopify GraphQL sync, and webhook processing tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select

from database.models.catalog import (
    CatalogSource,
    IngestRun,
    Merchant,
    MerchantOffer,
    MerchantProduct,
)
from database.models.catalog_auth import (
    CatalogAuthorizationEvidence,
    CatalogPermissionCode,
    CatalogPermissionStatus,
    CatalogSourcePermission,
    CatalogSourceStatus,
    EvidenceVerificationStatus,
    MerchantVerificationStatus,
)
from database.models.catalog_operations import CatalogSourceSchedule
from database.models.commerce_integration import (
    CommerceConnectionStatus,
    CommerceIntegration,
    CommerceSyncCheckpoint,
    ShopifyWebhookDelivery,
    WebhookDeliveryStatus,
)
from fashx.catalog.acquisition.adapters.partner_feed import PartnerFeedAdapter
from fashx.catalog.acquisition.automation_service import (
    dispatch_due_scheduled_syncs,
    execute_catalog_source_sync,
    execute_shopify_checkpoint_sync,
)
from fashx.catalog.acquisition.contract import SourceProduct
from fashx.catalog.acquisition.registry import AdapterRegistry, SourceConfig
from fashx.catalog.operations.manual_sync_service import ManualSyncService
from fashx.catalog.operations.schemas import ManualSyncRequest, SyncMode
from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.commerce.shopify.client import ShopifyGraphQLClient
from fashx.commerce.shopify.webhook_processor import (
    process_pending_webhooks,
    process_webhook_delivery,
)


async def _seed_merchant_and_source(
    session_factory,
    *,
    slug: str,
    adapter_name: str = "partner_feed",
) -> tuple[Merchant, CatalogSource]:
    now = datetime.now(UTC)
    async with session_factory() as session:
        merchant = Merchant(
            name=f"Merchant-{slug}",
            merchant_type="direct_brand",
            verification_status=MerchantVerificationStatus.VERIFIED.value,
        )
        session.add(merchant)
        await session.flush()

        source = CatalogSource(
            slug=slug,
            name=f"Source {slug}",
            kind="feed_url",
            status="cleared",
            rights_display=True,
            rights_tryon=True,
            image_policy="mirror",
            merchant_id=merchant.id,
            source_status=CatalogSourceStatus.ACTIVE.value,
            is_enabled=True,
            operational_status="ENABLED",
            adapter_name=adapter_name,
        )
        session.add(source)
        await session.flush()

        evidence = CatalogAuthorizationEvidence(
            source_id=source.id,
            evidence_type="PARTNER_CONTRACT",
            document_reference=f"https://docs.example.com/agreements/{slug}",
            verification_status=EvidenceVerificationStatus.VERIFIED.value,
            effective_at=now - timedelta(days=1),
        )
        session.add(evidence)
        await session.flush()

        for perm_code in (
            CatalogPermissionCode.PRODUCT_DATA_READ.value,
            CatalogPermissionCode.PRODUCT_DATA_STORE.value,
        ):
            session.add(
                CatalogSourcePermission(
                    source_id=source.id,
                    permission_code=perm_code,
                    permission_status=CatalogPermissionStatus.GRANTED.value,
                    granted_by="founder@fashxstudio.com",
                    evidence_id=evidence.id,
                    effective_at=now - timedelta(days=1),
                )
            )

        await session.commit()
        await session.refresh(merchant)
        await session.refresh(source)
        return merchant, source


@pytest.mark.asyncio
async def test_manual_sync_dispatches_and_executes_registered_source(session_factory) -> None:
    slug = f"auto-feed-{uuid4().hex[:8]}"
    merchant, source = await _seed_merchant_and_source(session_factory, slug=slug)

    registry = AdapterRegistry()
    adapter = PartnerFeedAdapter(
        config=SourceConfig(source_slug=slug, name=slug, kind="feed_url", image_policy="mirror"),
        feed_items=[
            SourceProduct(
                source_slug=slug,
                source_product_id="SKU-AUTO-001",
                title="Tailored Cotton Shirt",
                category="shirts",
                price_minor=149900,
                currency="INR",
                product_url=f"https://merchant.example.com/products/{slug}-1",
                image_url="https://cdn.example.com/shirt.jpg",
                in_stock=True,
                sizes=("M", "L"),
                image_rights="partner_authorized",
                tryon_rights=True,
            )
        ],
    )
    registry.register(adapter)

    dispatched: list[tuple[UUID, UUID]] = []
    async with session_factory() as session:
        svc = ManualSyncService(session, dispatch_sync=lambda s, r: dispatched.append((s, r)))
        sync_res = await svc.trigger_sync(
            source.id,
            ManualSyncRequest(sync_mode=SyncMode.FULL, idempotency_key=f"idemp-{uuid4().hex[:6]}"),
            merchant_id=merchant.id,
        )
        assert sync_res.status == "queued"
        assert dispatched == [(source.id, sync_res.run_id)]

    exec_res = await execute_catalog_source_sync(
        session_factory,
        source.id,
        run_id=sync_res.run_id,
        apply=True,
        adapter_registry=registry,
    )
    assert exec_res["status"] == "completed"
    assert exec_res["counts"]["inserted"] == 1

    async with session_factory() as session:
        run_row = await session.get(IngestRun, sync_res.run_id)
        assert run_row is not None
        assert run_row.status == "completed"
        assert run_row.counts["inserted"] == 1

    uow = CatalogUnitOfWork(session_factory)
    async with uow:
        candidates = await uow.canonical_garments.list_feed_candidates(limit=50)
        assert any(c.display_name == "Tailored Cotton Shirt" for c in candidates)


@pytest.mark.asyncio
async def test_due_schedule_dispatch_and_stale_run_recovery(session_factory) -> None:
    slug = f"sched-brand-{uuid4().hex[:8]}"
    merchant, source = await _seed_merchant_and_source(session_factory, slug=slug)
    past = datetime.now(UTC) - timedelta(minutes=15)

    async with session_factory() as session:
        session.add(
            CatalogSourceSchedule(
                source_id=source.id,
                merchant_id=merchant.id,
                enabled=True,
                sync_mode="INCREMENTAL",
                interval_minutes=30,
                next_run_at=past,
            )
        )
        await session.commit()

    enqueued: list[tuple[UUID, UUID]] = []
    res = await dispatch_due_scheduled_syncs(
        session_factory,
        enqueue_fn=lambda s, r: enqueued.append((s, r)),
    )
    assert res["scheduled_dispatched"] == 1
    assert len(enqueued) == 1
    assert enqueued[0][0] == source.id

    # Mark due run stale and verify sweep recovers it
    async with session_factory() as session:
        run = await session.get(IngestRun, enqueued[0][1])
        assert run is not None
        run.started_at = datetime.now(UTC) - timedelta(minutes=10)
        await session.commit()

    recovered_enqueued: list[tuple[UUID, UUID]] = []
    res2 = await dispatch_due_scheduled_syncs(
        session_factory,
        enqueue_fn=lambda s, r: recovered_enqueued.append((s, r)),
    )
    assert res2["queued_recovered"] == 1
    assert recovered_enqueued == [(source.id, enqueued[0][1])]


@pytest.mark.asyncio
async def test_shopify_checkpoint_sync_ingests_graphql_products(session_factory) -> None:
    slug = f"shopify-store-{uuid4().hex[:8]}"
    merchant, source = await _seed_merchant_and_source(
        session_factory, slug=slug, adapter_name="shopify"
    )
    shop_domain = "auto-demo.myshopify.com"

    async with session_factory() as session:
        integration = CommerceIntegration(
            merchant_id=merchant.id,
            source_id=source.id,
            provider="shopify",
            shop_domain=shop_domain,
            status=CommerceConnectionStatus.ACTIVE.value,
            secret_ref="/fashx/test/shopify-token",
        )
        session.add(integration)
        await session.flush()

        cp = CommerceSyncCheckpoint(
            integration_id=integration.id,
            merchant_id=merchant.id,
            sync_mode="FULL",
            status="QUEUED",
        )
        session.add(cp)
        await session.commit()
        await session.refresh(integration)
        await session.refresh(cp)

    def _mock_shopify_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "products": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "edges": [
                            {
                                "cursor": "cur-1",
                                "node": {
                                    "id": "gid://shopify/Product/9901",
                                    "title": "Linen Kurta Shirt",
                                    "description": "Breathable summer kurta",
                                    "handle": "linen-kurta-shirt",
                                    "vendor": "FashX Partner",
                                    "productType": "shirts",
                                    "status": "ACTIVE",
                                    "updatedAt": "2026-12-06T00:00:00Z",
                                    "onlineStoreUrl": f"https://{shop_domain}/products/linen-kurta-shirt",
                                    "images": {
                                        "edges": [
                                            {
                                                "node": {
                                                    "url": "https://cdn.shopify.com/linen-kurta.jpg",
                                                    "altText": "Kurta",
                                                    "width": 800,
                                                    "height": 1000,
                                                }
                                            }
                                        ]
                                    },
                                    "variants": {
                                        "edges": [
                                            {
                                                "node": {
                                                    "id": "gid://shopify/ProductVariant/501",
                                                    "title": "L",
                                                    "sku": "LKS-L",
                                                    "price": "2499.00",
                                                    "compareAtPrice": None,
                                                    "availableForSale": True,
                                                    "inventoryItem": {
                                                        "id": "gid://shopify/InventoryItem/701",
                                                        "tracked": True,
                                                    },
                                                }
                                            }
                                        ]
                                    },
                                },
                            }
                        ],
                    }
                }
            },
        )

    def _client_factory(domain: str, tok: str) -> ShopifyGraphQLClient:
        return ShopifyGraphQLClient(
            shop_domain=domain,
            access_token=tok,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(_mock_shopify_handler)),
        )

    sync_out = await execute_shopify_checkpoint_sync(
        session_factory,
        cp.id,
        secret_resolver=lambda _ref: "shpat_test_secret",
        shopify_client_factory=_client_factory,
    )
    assert sync_out["status"] == "COMPLETED"
    assert sync_out["counts"]["fetched"] == 1
    assert sync_out["counts"]["accepted"] == 1

    async with session_factory() as session:
        cp_after = await session.get(CommerceSyncCheckpoint, cp.id)
        integ_after = await session.get(CommerceIntegration, integration.id)
        assert cp_after is not None and cp_after.status == "COMPLETED"
        assert integ_after is not None and integ_after.last_synced_at is not None

    uow = CatalogUnitOfWork(session_factory)
    async with uow:
        candidates = await uow.canonical_garments.list_feed_candidates(limit=50)
        assert any(c.display_name == "Linen Kurta Shirt" for c in candidates)


@pytest.mark.asyncio
async def test_shopify_webhook_lifecycle_create_inventory_and_delete(session_factory) -> None:
    slug = f"shopify-wh-{uuid4().hex[:8]}"
    merchant, source = await _seed_merchant_and_source(
        session_factory, slug=slug, adapter_name="shopify"
    )
    shop_domain = "wh-demo.myshopify.com"

    async with session_factory() as session:
        integration = CommerceIntegration(
            merchant_id=merchant.id,
            source_id=source.id,
            provider="shopify",
            shop_domain=shop_domain,
            status=CommerceConnectionStatus.ACTIVE.value,
            secret_ref="/fashx/test/shopify-wh-token",
        )
        session.add(integration)
        await session.flush()

        create_deliv = ShopifyWebhookDelivery(
            integration_id=integration.id,
            merchant_id=merchant.id,
            delivery_id="wh-create-1",
            topic="products/create",
            shop_domain=shop_domain,
            payload={
                "id": 778899,
                "admin_graphql_api_id": "gid://shopify/Product/778899",
                "title": "Webhook Draped Jacket",
                "vendor": "WH Brand",
                "product_type": "jackets",
                "handle": "webhook-draped-jacket",
                "status": "active",
                "variants": [
                    {
                        "id": 1122,
                        "title": "M",
                        "price": "3299.00",
                        "inventory_management": "shopify",
                        "inventory_quantity": 4,
                    }
                ],
                "images": [{"src": "https://cdn.shopify.com/jacket.jpg"}],
            },
            payload_hash="hash-create",
            status=WebhookDeliveryStatus.RECEIVED.value,
        )
        session.add(create_deliv)
        await session.commit()
        create_id = create_deliv.id

    sweep_res = await process_pending_webhooks(session_factory)
    assert sweep_res["processed"] == 1

    uow = CatalogUnitOfWork(session_factory)
    async with uow:
        candidates = await uow.canonical_garments.list_feed_candidates(limit=50)
        assert any(c.display_name == "Webhook Draped Jacket" for c in candidates)

    # Zero inventory webhook removes product from active feed candidates
    async with session_factory() as session:
        inv_zero = ShopifyWebhookDelivery(
            integration_id=integration.id,
            merchant_id=merchant.id,
            delivery_id="wh-inv-zero",
            topic="inventory_levels/update",
            shop_domain=shop_domain,
            payload={"product_id": 778899, "available": 0},
            payload_hash="hash-zero",
            status=WebhookDeliveryStatus.RECEIVED.value,
        )
        session.add(inv_zero)
        await session.commit()
        inv_zero_id = inv_zero.id

    assert await process_webhook_delivery(session_factory, inv_zero_id) == "PROCESSED"
    async with uow:
        candidates = await uow.canonical_garments.list_feed_candidates(limit=50)
        assert not any(c.display_name == "Webhook Draped Jacket" for c in candidates)

    # Restock + products/delete takedown
    async with session_factory() as session:
        inv_restock = ShopifyWebhookDelivery(
            integration_id=integration.id,
            merchant_id=merchant.id,
            delivery_id="wh-inv-restock",
            topic="inventory_levels/update",
            shop_domain=shop_domain,
            payload={"product_id": 778899, "available": 3},
            payload_hash="hash-restock",
            status=WebhookDeliveryStatus.RECEIVED.value,
        )
        del_wh = ShopifyWebhookDelivery(
            integration_id=integration.id,
            merchant_id=merchant.id,
            delivery_id="wh-delete-1",
            topic="products/delete",
            shop_domain=shop_domain,
            payload={"id": 778899},
            payload_hash="hash-delete",
            status=WebhookDeliveryStatus.RECEIVED.value,
        )
        session.add_all([inv_restock, del_wh])
        await session.commit()
        inv_restock_id = inv_restock.id
        del_id = del_wh.id

    assert await process_webhook_delivery(session_factory, inv_restock_id) == "PROCESSED"
    assert await process_webhook_delivery(session_factory, del_id) == "PROCESSED"

    async with session_factory() as session:
        mp = await session.scalar(
            select(MerchantProduct).where(MerchantProduct.merchant_id == merchant.id)
        )
        mo = await session.scalar(
            select(MerchantOffer).where(MerchantOffer.merchant_id == merchant.id)
        )
        create_rec = await session.get(ShopifyWebhookDelivery, create_id)
        assert create_rec is not None and create_rec.status == "PROCESSED"
        assert mp is not None and mp.status == "inactive"
        assert mo is not None and mo.takedown_status == "MERCHANT_REMOVED" and mo.in_stock is False

    async with uow:
        candidates = await uow.canonical_garments.list_feed_candidates(limit=50)
        assert not any(c.display_name == "Webhook Draped Jacket" for c in candidates)
