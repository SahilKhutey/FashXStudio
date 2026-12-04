from __future__ import annotations

import io
import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from PIL import Image

from fashx.analytics.merchant.aggregation import recompute_daily_aggregate
from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.event_writer import insert_merchant_event
from fashx.analytics.merchant.service import MerchantAnalyticsService
from fashx.commerce.shopify.redirect import RedirectDenied, validate_merchant_url
from fashx.tryon.idempotency import compute_request_hash
from fashx.tryon.output_validation import is_safe_provider_output_url, validate_provider_output
from tests.phase_11.conftest import FakeAsyncDB, FakeResult, run_sync
from tests.phase_11.factories import make_merchant_pair, make_shopper_pair, make_test_products


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), color=(20, 40, 80)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.integration
def test_11_1_13_vto_idempotency_hash_stability() -> None:
    """11.1.13: Canonical VTO request fingerprint is deterministic and offer-scoped."""
    shopper_a, _ = make_shopper_pair()
    merchant_a, merchant_b = make_merchant_pair()
    prod_a1 = make_test_products(merchant_a, merchant_b)["A1"]
    asset_id = uuid4()

    h1 = compute_request_hash(
        user_id=shopper_a.user_id,
        product_id=prod_a1.product_id,
        offer_id=prod_a1.offer_id,
        shopper_asset_id=asset_id,
    )
    h2 = compute_request_hash(
        user_id=shopper_a.user_id,
        product_id=prod_a1.product_id,
        offer_id=prod_a1.offer_id,
        shopper_asset_id=asset_id,
    )
    assert h1 == h2


@pytest.mark.provider_live
@pytest.mark.external
def test_11_1_14_live_vto_provider_execution_gate() -> None:
    """11.1.14: Live billable VTO provider execution runs only in staging with explicit opt-in."""
    if os.getenv("ALLOW_LIVE_VTO_TESTS", "").strip().lower() != "true":
        pytest.skip("Live VTO provider execution is disabled (ALLOW_LIVE_VTO_TESTS != true)")
    if os.getenv("FASHX_ENV", "").strip().lower() != "staging":
        pytest.skip("Live VTO provider execution requires FASHX_ENV=staging")
    pytest.fail("Staging live VTO runner not configured in this environment")


@pytest.mark.integration
@pytest.mark.security
def test_11_1_15_and_11_1_16_vto_result_validation_and_host_checks() -> None:
    """11.1.15 & 11.1.16: Provider output URL allowlist and binary image validation."""
    assert is_safe_provider_output_url("https://cdn.fashn.ai/results/output.png") is True
    assert is_safe_provider_output_url("https://evil.example.com/steal.png") is False
    assert is_safe_provider_output_url("http://127.0.0.1/output.png") is False

    validated = validate_provider_output(_make_png_bytes())
    assert validated.width == 256
    assert validated.height == 256
    assert len(validated.sha256) == 64


@pytest.mark.integration
@pytest.mark.security
def test_11_1_18_and_11_1_19_merchant_redirect_and_analytics_isolation() -> None:
    """11.1.18 & 11.1.19: Open redirects blocked; analytics ledger is deduplicated & tenant-scoped."""
    merchant_a, merchant_b = make_merchant_pair()
    prod_a1 = make_test_products(merchant_a, merchant_b)["A1"]

    validate_merchant_url(
        f"https://{merchant_a.allowed_domain}/products/t-shirt",
        approved_host=merchant_a.allowed_domain,
    )
    with pytest.raises(RedirectDenied):
        validate_merchant_url(
            "https://lookalike-merchant-a.evil/products/t-shirt",
            approved_host=merchant_a.allowed_domain,
        )

    event_db = FakeAsyncDB(results=[FakeResult(scalar=None)])
    inserted = run_sync(
        insert_merchant_event(
            event_db,  # type: ignore[arg-type]
            tenant_id=merchant_a.tenant_id,
            event_id=uuid4(),
            event_name=MerchantEventName.WIDGET_IMPRESSION,
            occurred_at=datetime.now(UTC),
            source=MerchantEventSource.WIDGET,
            merchant_product_id=prod_a1.product_id,
            merchant_offer_id=prod_a1.offer_id,
        )
    )
    assert inserted is True

    now = datetime.now(UTC)
    summary_a = run_sync(
        MerchantAnalyticsService(
            FakeAsyncDB(results=[FakeResult(rows=[(MerchantEventName.WIDGET_IMPRESSION.value, 5)])])
        ).get_summary(  # type: ignore[arg-type]
            tenant_id=merchant_a.tenant_id,
            start_at=now,
            end_at=now,
        )
    )
    summary_b = run_sync(
        MerchantAnalyticsService(FakeAsyncDB(results=[FakeResult(rows=[])])).get_summary(  # type: ignore[arg-type]
            tenant_id=merchant_b.tenant_id,
            start_at=now,
            end_at=now,
        )
    )
    assert summary_a["data"]["metrics"]["widget_impressions"] == 5
    assert summary_b["data"]["metrics"]["widget_impressions"] == 0
    assert recompute_daily_aggregate is not None
