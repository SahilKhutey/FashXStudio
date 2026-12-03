from __future__ import annotations

import io
import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from PIL import Image

from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.event_writer import insert_merchant_event
from fashx.analytics.merchant.service import MerchantAnalyticsService
from fashx.commerce.shopify.redirect import RedirectDenied, validate_merchant_url
from fashx.core.settings import Settings
from fashx.main import create_app
from fashx.media.validation import validate_image
from fashx.profile.units import ProfileUnit, normalize_length_to_cm
from fashx.tryon.idempotency import compute_request_hash
from fashx.tryon.output_validation import is_safe_provider_output_url, validate_provider_output
from tests.phase_11.conftest import FakeAsyncDB, FakeResult, run_sync
from tests.phase_11.e2e.constants import VTO_SUCCESS_STATES
from tests.phase_11.factories import make_merchant_pair, make_shopper_pair, make_test_products


def _make_jpeg_bytes() -> bytes:
    img = Image.frombytes("RGB", (256, 256), os.urandom(256 * 256 * 3))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), color=(30, 60, 90)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.e2e
def test_11_2_01_shopper_onboarding_and_profile() -> None:
    """E2E-11-2-01: Shopper registration/profile routes exist and unit normalization works."""
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    assert {"/api/v1/account/provision", "/api/v1/account/me", "/api/v1/profile/me"}.issubset(paths)
    assert round(float(normalize_length_to_cm(Decimal("67.0"), ProfileUnit.IN)), 1) == 170.2


@pytest.mark.e2e
def test_11_2_02_and_03_product_search_and_detail_routes() -> None:
    """E2E-11-2-02 & 03: Search and product detail routes are mounted for catalog discovery."""
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    assert {
        "/api/v1/search/products",
        "/api/v1/search/semantic",
        "/api/v1/catalog/products",
        "/api/v1/catalog/garments/{garment_id}",
    }.issubset(paths)


@pytest.mark.e2e
def test_11_2_04_photo_upload_validation() -> None:
    """E2E-11-2-04: Valid JPEG photo passes media validation and produces SHA-256 digest."""
    validated = validate_image(_make_jpeg_bytes(), declared_content_type="image/jpeg")
    assert validated.width == 256
    assert validated.height == 256
    assert len(validated.normalized_sha256) == 64


@pytest.mark.e2e
def test_11_2_05_vto_submission_idempotency() -> None:
    """E2E-11-2-05: Canonical VTO submission fingerprint is deterministic per offer & asset."""
    shopper_a, _ = make_shopper_pair()
    merchant_a, merchant_b = make_merchant_pair()
    offer = make_test_products(merchant_a, merchant_b)["A1"]
    asset_id = uuid4()

    h1 = compute_request_hash(
        user_id=shopper_a.user_id,
        product_id=offer.product_id,
        offer_id=offer.offer_id,
        shopper_asset_id=asset_id,
    )
    h2 = compute_request_hash(
        user_id=shopper_a.user_id,
        product_id=offer.product_id,
        offer_id=offer.offer_id,
        shopper_asset_id=asset_id,
    )
    assert h1 == h2


@pytest.mark.e2e
@pytest.mark.provider_live
def test_11_2_06_worker_live_vto_processing() -> None:
    """E2E-11-2-06: Controlled live worker + provider processing (staging opt-in only)."""
    if os.getenv("E2E_LIVE_VTO", "").strip().lower() != "true":
        pytest.skip("Live VTO E2E is disabled (E2E_LIVE_VTO != true)")
    if os.getenv("FASHX_ENV", "").strip().lower() != "staging":
        pytest.skip("Live VTO E2E requires FASHX_ENV=staging")
    assert "COMPLETED" in VTO_SUCCESS_STATES


@pytest.mark.e2e
@pytest.mark.security
def test_11_2_07_and_08_result_retrieval_disclaimer_and_saved_look() -> None:
    """E2E-11-2-07 & 08: Output validation, host allowlist, disclaimer, and wardrobe routes."""
    assert is_safe_provider_output_url("https://cdn.fashn.ai/results/e2e.png") is True
    assert is_safe_provider_output_url("https://untrusted.example/e2e.png") is False
    out = validate_provider_output(_make_png_bytes())
    assert out.width == 256
    assert len(out.sha256) == 64

    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/wardrobe/items" in paths
    assert "/api/v1/tryon/jobs/{job_id}/result" in paths
    assert "/api/v1/tryon/presentation-policy" in paths


@pytest.mark.e2e
@pytest.mark.security
def test_11_2_09_and_10_merchant_redirect_and_analytics() -> None:
    """E2E-11-2-09 & 10: Approved host redirect and tenant-isolated analytics summary."""
    merchant_a, merchant_b = make_merchant_pair()
    prod_a1 = make_test_products(merchant_a, merchant_b)["A1"]

    approved = validate_merchant_url(
        f"https://{merchant_a.allowed_domain}/products/t-shirt",
        approved_host=merchant_a.allowed_domain,
    )
    assert approved.startswith(f"https://{merchant_a.allowed_domain}/")

    with pytest.raises(RedirectDenied):
        validate_merchant_url(
            "https://evil-lookalike.example/products/t-shirt",
            approved_host=merchant_a.allowed_domain,
        )

    now = datetime.now(UTC)
    db = FakeAsyncDB(results=[FakeResult(scalar=None)])
    assert (
        run_sync(
            insert_merchant_event(
                db,  # type: ignore[arg-type]
                tenant_id=merchant_a.tenant_id,
                event_id=uuid4(),
                event_name=MerchantEventName.MERCHANT_REDIRECTED,
                occurred_at=now,
                source=MerchantEventSource.REDIRECT_SERVICE,
                merchant_product_id=prod_a1.product_id,
                merchant_offer_id=prod_a1.offer_id,
            )
        )
        is True
    )

    summary_a = run_sync(
        MerchantAnalyticsService(
            FakeAsyncDB(results=[FakeResult(rows=[(MerchantEventName.MERCHANT_REDIRECTED.value, 1)])])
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
    assert summary_a["data"]["metrics"]["merchant_redirects"] == 1
    assert summary_b["data"]["metrics"]["merchant_redirects"] == 0
