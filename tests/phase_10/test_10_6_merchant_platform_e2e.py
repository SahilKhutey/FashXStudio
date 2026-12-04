from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.commerce_integration import CommerceConnectionStatus, CommerceIntegration
from database.models.merchant_analytics import MerchantAnalyticsDaily
from database.models.tenant import MerchantStatus
from fashx.analytics.merchant.aggregation import recompute_daily_aggregate
from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.event_writer import insert_merchant_event
from fashx.analytics.merchant.service import MerchantAnalyticsService
from fashx.b2b import widget as b2b_widget
from fashx.b2b.auth.context import MerchantContext
from fashx.b2b.auth.permissions import MerchantPermission, permissions_for_role
from fashx.b2b.tenants.service import MerchantTenantService
from fashx.b2b.widget_core.origin_service import verify_tenant_origin
from fashx.b2b.widget_core.session_service import WidgetSessionService
from fashx.commerce.shopify.mapper import map_shopify_product
from fashx.commerce.shopify.redirect import validate_merchant_url
from fashx.commerce.shopify.webhook_service import ShopifyWebhookService
from fashx.core.settings import Settings
from fashx.main import create_app
from fashx.merchant_dashboard.dependencies import resolve_merchant_context
from fashx.merchant_dashboard.export_service import safe_csv_cell


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(
        self,
        *,
        scalar: Any = None,
        scalars: list[Any] | None = None,
        rows: list[tuple[Any, ...]] | None = None,
    ) -> None:
        self._scalar = scalar
        self._scalars = scalars or []
        self._rows = rows or []

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[Any]:
        return self._rows if self._rows else self._scalars


class _FakeDB:
    def __init__(self, results: list[_Result]) -> None:
        self._results = list(results)
        self.added: list[Any] = []

    def get_bind(self) -> None:
        return None

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return self._results.pop(0)


def test_phase10_routes_and_no_demo_artifacts_remain() -> None:
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    required_routes = {
        "/api/v1/merchant/me",
        "/api/v1/merchant/settings",
        "/api/v1/merchant/members",
        "/api/v1/platform/merchants",
        "/widget/v1/config/{public_widget_id}",
        "/widget/v1/session",
        "/widget/v1/uploads",
        "/widget/v1/tryon",
        "/api/v1/merchant/dashboard/overview",
        "/api/v1/merchant/dashboard/exports",
        "/api/v1/merchant/dashboard/support",
        "/api/v1/merchant/commerce/connections",
        "/api/v1/merchant/commerce/shopify/connect",
        "/api/v1/webhooks/shopify/products",
        "/api/v1/merchant/analytics/summary",
        "/api/v1/merchant/analytics/funnel",
    }
    missing = required_routes - paths
    assert not missing, f"Missing Phase 10 routes: {sorted(missing)}"

    assert not hasattr(b2b_widget, "_ACTIVE_KEYS")
    assert not hasattr(b2b_widget, "_ACTIVE_SESSIONS")

    repo_root = Path(__file__).resolve().parents[2]
    dashboard_src = (repo_root / "backend/fashx/b2b/dashboard.py").read_text(encoding="utf-8")
    widget_js = (repo_root / "static/widget/v2/fashx-widget.js").read_text(encoding="utf-8")
    for forbidden in ("House of Indya", "house-of-indya", "fit_score", "X-FashX-Key", "/dev-files/"):
        assert forbidden not in dashboard_src
        assert forbidden not in widget_js


def test_phase10_end_to_end_merchant_journey_and_cross_tenant_isolation() -> None:
    actor_a = uuid4()
    merchant_b_id = uuid4()

    # 1. Tenant onboarding & lifecycle (10.1)
    tenant_db = _FakeDB([_Result(scalar=None)])
    tenant_svc = MerchantTenantService(tenant_db)  # type: ignore[arg-type]
    tenant_a = _run(tenant_svc.create_pending_tenant(slug="merchant-a", name="Merchant A", actor_id=actor_a))
    tenant_db._results.append(_Result(scalar=tenant_a))
    _run(tenant_svc.approve_tenant(tenant_id=tenant_a.id, actor_id=actor_a))
    assert tenant_a.status == MerchantStatus.ACTIVE.value

    ctx_a = MerchantContext(
        user_id=actor_a,
        tenant_id=tenant_a.id,
        membership_id=uuid4(),
        role="OWNER",
        permissions=permissions_for_role("OWNER"),
        tenant_status=tenant_a.status,
        membership_status="active",
    )
    assert ctx_a.allows(MerchantPermission.MERCHANT_READ.value)

    # Cross-tenant membership selector denied (10.3 / 10.6)
    with pytest.raises(HTTPException) as iso_exc:
        _run(
            resolve_merchant_context(
                _FakeDB([_Result(scalar=None)]),  # type: ignore[arg-type]
                user_id=actor_a,
                selected_merchant_id=merchant_b_id,
            )
        )
    assert iso_exc.value.status_code == 403

    # 2. Commerce product normalization, webhook acceptance & redirect (10.4)
    integration = CommerceIntegration(
        id=uuid4(),
        merchant_id=merchant_b_id,
        provider="shopify",
        shop_domain="merchant-a.myshopify.com",
        status=CommerceConnectionStatus.ACTIVE.value,
        secret_ref=f"/fashx/merchants/{merchant_b_id}/shopify-access-token",
    )
    wh_status = _run(
        ShopifyWebhookService(_FakeDB([_Result(scalar=None)])).accept_delivery(  # type: ignore[arg-type]
            integration=integration,
            topic="products/create",
            delivery_id="deliv-10-6",
            event_id="evt-10-6",
            raw_body=b"{}",
            payload={},
        )
    )
    assert wh_status == "ACCEPTED"

    mapped = map_shopify_product(
        {
            "id": "gid://shopify/Product/999",
            "title": "Linen Kurta",
            "vendor": "Studio Brand",
            "onlineStoreUrl": "https://merchant-a.myshopify.com/products/linen-kurta",
            "variants": {"edges": []},
            "images": {"edges": []},
        },
        source_id="src-a",
        shop_currency="INR",
    )
    assert mapped["brand"] == "Studio Brand"
    assert (
        validate_merchant_url(
            mapped["merchant_product_url"],
            approved_host="merchant-a.myshopify.com",
        )
        == "https://merchant-a.myshopify.com/products/linen-kurta"
    )

    # 3. Widget origin & hashed session (10.2)
    origin_ok = _run(
        verify_tenant_origin(
            _FakeDB([_Result(scalars=["merchant-a.myshopify.com"])]),  # type: ignore[arg-type]
            tenant_id=tenant_a.id,
            origin="https://merchant-a.myshopify.com",
        )
    )
    assert origin_ok == "https://merchant-a.myshopify.com"
    session, raw_tok = _run(
        WidgetSessionService(_FakeDB([])).create_session(  # type: ignore[arg-type]
            tenant_id=tenant_a.id,
            widget_config_id=uuid4(),
            merchant_product_id=uuid4(),
            merchant_offer_id=uuid4(),
            external_product_id="gid://shopify/Product/999",
            shopper_ip_hash="iphash",
            origin_domain=origin_ok,
            consent_policy_version="2026.1",
        )
    )
    assert raw_tok.startswith("wses_")
    assert session.token_hash != raw_tok

    # 4. Analytics event insertion, rollup & dashboard safety (10.5 & 10.3)
    now = datetime.now(UTC)
    assert _run(
        insert_merchant_event(
            _FakeDB([_Result(scalar=None)]),  # type: ignore[arg-type]
            tenant_id=tenant_a.id,
            event_id=uuid4(),
            event_name=MerchantEventName.WIDGET_IMPRESSION,
            occurred_at=now,
            source=MerchantEventSource.WIDGET.value,
            properties={"placement": "pdp", "widget_version": "2.0.0", "surface": "pdp"},
        )
    )
    rollup = _run(
        recompute_daily_aggregate(
            _FakeDB(
                [
                    _Result(rows=[(MerchantEventName.WIDGET_IMPRESSION.value, 1)]),
                    _Result(
                        scalar=MerchantAnalyticsDaily(
                            id=uuid4(),
                            tenant_id=tenant_a.id,
                            metric_date=date(2026, 12, 2),
                        )
                    ),
                ]
            ),  # type: ignore[arg-type]
            tenant_id=tenant_a.id,
            metric_date=date(2026, 12, 2),
        )
    )
    assert rollup.widget_impressions == 1

    summary = _run(
        MerchantAnalyticsService(
            _FakeDB([_Result(rows=[(MerchantEventName.WIDGET_IMPRESSION.value, 1)])])  # type: ignore[arg-type]
        ).get_summary(
            tenant_id=tenant_a.id,
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=1),
        )
    )
    assert summary["data"]["data_quality"]["transaction_data_available"] is False
    assert safe_csv_cell("=1+1") == "'=1+1"
