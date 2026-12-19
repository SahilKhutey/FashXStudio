"""Phase 13.21 regression tests for widget backend and merchant product URL validation."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from PIL import Image
from pydantic import ValidationError

from database.models.tenant import (
    MerchantStatus,
    WidgetConfigStatus,
    WidgetUploadReservation,
    WidgetUploadStatus,
)
from fashx.b2b.dashboard import MerchantProductPayload
from fashx.b2b.widget import create_widget_session
from fashx.b2b.widget_core.schemas import WidgetSessionCreate
from fashx.b2b.widget_core.tryon_service import WidgetTryOnService
from fashx.b2b.widget_core.upload_service import WidgetUploadService


def _result(scalar=None, first=None):
    r = MagicMock()
    r.scalar_one_or_none.return_value = scalar
    r.first.return_value = first
    return r


def _rotated_jpeg() -> bytes:
    img = Image.new("RGB", (400, 200), (90, 130, 180))
    exif = img.getexif()
    exif[274] = 6  # Rotate 90 degrees CW -> post-transpose size is (200, 400)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


@pytest.mark.asyncio
async def test_create_widget_session_rejects_malformed_offer_id_with_422() -> None:
    cfg = SimpleNamespace(
        id=uuid4(),
        public_widget_id="w_public_01",
        status=WidgetConfigStatus.ACTIVE.value,
        allowed_origins=["https://shop.example"],
        consent_policy_version="2026.1",
        theme={},
        features={},
        privacy_policy_url="https://shop.example/privacy",
    )
    tenant = SimpleNamespace(id=uuid4(), name="Shop", status=MerchantStatus.ACTIVE.value)
    product = SimpleNamespace(
        id=uuid4(),
        external_product_id="sku-1",
        title="Kurta",
        category="tops",
        image_url="https://shop.example/img.jpg",
    )
    db = SimpleNamespace(execute=AsyncMock(side_effect=[_result(first=(cfg, tenant)), _result(scalar=product)]))
    req = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), state=SimpleNamespace(request_id="req-1"))
    payload = WidgetSessionCreate(
        widget_id="w_public_01",
        product_id="sku-1",
        offer_id="not-a-valid-uuid",
        widget_version="2.0.0",
    )

    with patch("fashx.b2b.widget.verify_tenant_origin", new=AsyncMock(return_value="https://shop.example")):
        with pytest.raises(HTTPException) as exc:
            await create_widget_session(req, payload, origin="https://shop.example", db=db)

    assert exc.value.status_code == 422
    assert exc.value.detail == "INVALID_OFFER_ID"


@pytest.mark.asyncio
async def test_widget_upload_short_circuits_validated_and_uses_post_exif_dimensions() -> None:
    session = SimpleNamespace(id=uuid4(), tenant_id=uuid4())
    past = datetime.now(UTC) - timedelta(minutes=10)
    already_done = WidgetUploadReservation(
        id=uuid4(),
        tenant_id=session.tenant_id,
        session_id=session.id,
        storage_key="k/done",
        content_type="image/jpeg",
        size_bytes=123,
        status=WidgetUploadStatus.VALIDATED.value,
        expires_at=past,
    )
    storage = MagicMock()
    db_done = SimpleNamespace(execute=AsyncMock(return_value=_result(scalar=already_done)))
    returned = await WidgetUploadService(db_done, storage).complete_reservation(
        session=session,
        upload_id=already_done.id,
    )
    assert returned.status == WidgetUploadStatus.VALIDATED.value
    storage.get.assert_not_called()

    # Fresh upload with EXIF orientation=6 must persist post-transpose dimensions (200x400)
    fresh = WidgetUploadReservation(
        id=uuid4(),
        tenant_id=session.tenant_id,
        session_id=session.id,
        storage_key="k/fresh",
        content_type="image/jpeg",
        size_bytes=1000,
        status=WidgetUploadStatus.RESERVED.value,
        expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )
    storage.get.return_value = _rotated_jpeg()
    db_fresh = SimpleNamespace(execute=AsyncMock(return_value=_result(scalar=fresh)))
    validated = await WidgetUploadService(db_fresh, storage).complete_reservation(
        session=session,
        upload_id=fresh.id,
    )
    assert validated.width_px == 200
    assert validated.height_px == 400


@pytest.mark.asyncio
async def test_widget_tryon_service_prefers_artifact_result_key() -> None:
    job_id = uuid4()
    session = SimpleNamespace(tryon_job_id=job_id)
    tenant = SimpleNamespace(status=MerchantStatus.ACTIVE.value)
    job = SimpleNamespace(id=job_id, status="completed", artifact_key=None)
    artifact = SimpleNamespace(id=uuid4(), result_key="results/real-render.jpg", artifact_key="art/key.jpg")
    db = SimpleNamespace(
        execute=AsyncMock(side_effect=[_result(scalar=job), _result(scalar=artifact)])
    )
    storage = MagicMock()
    storage.signed_get_url.return_value = "https://cdn.example/signed"

    out = await WidgetTryOnService(db, storage).get_signed_result(
        session=session,
        tenant=tenant,
        job_id=job_id,
    )
    storage.signed_get_url.assert_called_once_with("results/real-render.jpg", ttl_s=300)
    assert out["result"]["image_url"] == "https://cdn.example/signed"


def test_merchant_product_payload_requires_https_image_url_without_credentials() -> None:
    ok = MerchantProductPayload(
        external_product_id="p-1",
        title="Linen Shirt",
        handle="linen-shirt",
        category="tops",
        image_url="https://cdn.example.com/shirt.jpg",
    )
    assert ok.image_url == "https://cdn.example.com/shirt.jpg"

    for bad_url in (
        "http://cdn.example.com/shirt.jpg",
        "javascript:alert(1)",
        "https://user:pass@cdn.example.com/shirt.jpg",
    ):
        with pytest.raises(ValidationError):
            MerchantProductPayload(
                external_product_id="p-1",
                title="Linen Shirt",
                handle="linen-shirt",
                category="tops",
                image_url=bad_url,
            )
