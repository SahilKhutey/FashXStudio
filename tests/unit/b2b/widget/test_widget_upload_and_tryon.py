from __future__ import annotations

import io
from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException
from PIL import Image

from database.models.tenant import (
    MerchantStatus,
    Tenant,
    WidgetSession,
    WidgetSessionStatus,
    WidgetUploadReservation,
    WidgetUploadStatus,
)
from database.models.tryon import TryOnArtifact, TryOnJob
from fashx.b2b.widget_core.analytics_service import sanitize_event_context
from fashx.b2b.widget_core.tryon_service import WidgetTryOnService
from fashx.b2b.widget_core.upload_service import WidgetUploadService
from fashx.security.errors import ApiError


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, scalar: Any = None) -> None:
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar


class _FakeDB:
    def __init__(self, scalars: list[Any]) -> None:
        self._scalars = list(scalars)
        self.added: list[Any] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return _Result(self._scalars.pop(0))


class _FakeStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def create_upload_url(self, key: str, content_type: str = "image/jpeg", ttl_s: int = 300) -> str:
        return f"https://s3.example.com/upload/{key}?ttl={ttl_s}&ct={content_type}"

    def put(self, key: str, data: bytes, content_type: str = "image/jpeg") -> None:
        self.objects[key] = data

    def get(self, key: str) -> bytes:
        return self.objects[key]

    def signed_get_url(self, key: str, ttl_s: int = 300) -> str:
        return f"https://s3.example.com/get/{key}?X-Amz-Expires={ttl_s}"


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(12, 34, 56)).save(buf, format="PNG")
    return buf.getvalue()


def test_widget_upload_reservation_and_image_validation() -> None:
    session = WidgetSession(
        id=uuid4(),
        tenant_id=uuid4(),
        session_token="tok",
        shopper_ip_hash="ip",
        external_product_id="sku-1",
        status=WidgetSessionStatus.ACTIVE.value,
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
    )
    storage = _FakeStorage()
    db_res = _FakeDB([])
    upload_svc = WidgetUploadService(db_res, storage)  # type: ignore[arg-type]

    reservation, url = _run(
        upload_svc.create_reservation(
            session=session,
            content_type="image/png",
            size_bytes=1024,
        )
    )
    assert reservation.storage_key.startswith(f"widget-uploads/{session.tenant_id}/{session.id}/")
    assert "https://s3.example.com/upload/" in url

    png_bytes = _make_png_bytes()
    storage.put(reservation.storage_key, png_bytes, content_type="image/png")

    db_complete = _FakeDB([reservation])
    completed = _run(
        WidgetUploadService(db_complete, storage).complete_reservation(  # type: ignore[arg-type]
            session=session,
            upload_id=reservation.id,
        )
    )
    assert completed.status == WidgetUploadStatus.VALIDATED.value
    assert completed.width_px == 64
    assert completed.height_px == 64
    assert completed.sha256_hex is not None


def test_widget_tryon_requires_consent_and_returns_honest_fit_and_signed_url() -> None:
    tenant = Tenant(
        id=uuid4(),
        slug="merchant-a",
        name="Merchant A",
        status=MerchantStatus.ACTIVE.value,
    )
    session = WidgetSession(
        id=uuid4(),
        tenant_id=tenant.id,
        session_token="tok",
        shopper_ip_hash="ip",
        external_product_id="sku-1",
        status=WidgetSessionStatus.ACTIVE.value,
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
    )
    storage = _FakeStorage()

    # Missing consent is rejected
    with pytest.raises(ApiError) as consent_exc:
        _run(
            WidgetTryOnService(_FakeDB([]), storage).validate_submission_preconditions(  # type: ignore[arg-type]
                session=session,
                upload_id=uuid4(),
            )
        )
    assert consent_exc.value.status == 403
    assert consent_exc.value.detail == "CONSENT_REQUIRED"

    # With consent + validated upload, preconditions pass
    session.consent_granted_at = datetime.now(UTC)
    upload = WidgetUploadReservation(
        id=uuid4(),
        tenant_id=tenant.id,
        session_id=session.id,
        storage_key="widget-uploads/key",
        content_type="image/png",
        size_bytes=123,
        status=WidgetUploadStatus.VALIDATED.value,
        expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )
    validated = _run(
        WidgetTryOnService(_FakeDB([upload]), storage).validate_submission_preconditions(  # type: ignore[arg-type]
            session=session,
            upload_id=upload.id,
        )
    )
    assert validated.id == upload.id

    # Completed job returns signed URL, visual disclosure, and honest unavailable fit guidance
    job_id = uuid4()
    session.tryon_job_id = job_id
    job = TryOnJob(id=job_id, status="completed", artifact_key="u/widget/tryon/res.png")
    artifact = TryOnArtifact(id=uuid4(), job_id=job_id)
    res = _run(
        WidgetTryOnService(_FakeDB([job, artifact]), storage).get_signed_result(  # type: ignore[arg-type]
            session=session,
            tenant=tenant,
            job_id=job_id,
        )
    )
    assert res["result"]["image_url"].startswith("https://s3.example.com/get/")
    assert "visual simulation" in res["disclosure"]["message"].lower()
    assert res["fit_guidance"]["status"] == "INSUFFICIENT_DATA"
    assert res["fit_guidance"]["recommended_size"] is None
    assert res["fit_guidance"]["fit_guaranteed"] is False

    # Cross-session job access is denied
    other_session = WidgetSession(
        id=uuid4(),
        tenant_id=tenant.id,
        session_token="other",
        shopper_ip_hash="ip",
        external_product_id="sku-1",
        status=WidgetSessionStatus.ACTIVE.value,
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
        tryon_job_id=uuid4(),
    )
    with pytest.raises(HTTPException) as job_exc:
        _run(
            WidgetTryOnService(_FakeDB([]), storage).get_job_for_session(  # type: ignore[arg-type]
                session=other_session,
                job_id=job_id,
            )
        )
    assert job_exc.value.status_code == 404


def test_analytics_sanitization_and_browser_v2_assets_free_of_demo_secrets() -> None:
    cleaned = sanitize_event_context(
        {
            "widget_version": "2.0.0",
            "photo_base64": "secret",
            "signed_url": "https://s3.example.com/x",
            "session_token": "wses_secret",
            "api_key": "fx_live_secret",
        }
    )
    assert cleaned == {"widget_version": "2.0.0"}

    repo_root = Path(__file__).resolve().parents[4]
    js_text = (repo_root / "static/widget/v2/fashx-widget.js").read_text(encoding="utf-8")
    fixture_text = (repo_root / "tests/fixtures/widget/merchant-product.html").read_text(
        encoding="utf-8"
    )
    for forbidden_marker in ("X-FashX-Key", "house-of-indya", "fit_score", "/dev-files/"):
        assert forbidden_marker not in js_text
        assert forbidden_marker not in fixture_text
