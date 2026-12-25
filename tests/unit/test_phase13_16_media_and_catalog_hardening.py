"""Phase 13.16 regression tests for media cleanup/telemetry and catalog SSRF/schedule hardening."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest
from PIL import Image, ImageDraw

from database.models.catalog import CatalogSource, Merchant
from database.models.catalog_operations import CatalogSourceSchedule
from database.models.media import MediaUpload, UserMedia
from fashx.catalog.acquisition.adapters.authorized_http_feed import AuthorizedHttpFeedAdapter
from fashx.catalog.acquisition.automation_service import execute_catalog_source_sync
from fashx.catalog.acquisition.contracts_v2 import SourceHealthState
from fashx.catalog.acquisition.http_client import (
    SecurityViolationError,
    SourceHttpClient,
    validate_source_url,
)
from fashx.catalog.acquisition.registry import AdapterRegistry, SourceConfig
from fashx.catalog.operations.sync_schedule_service import SyncScheduleService
from fashx.media.service import MediaUploadService


def _jpeg_bytes() -> bytes:
    img = Image.new("RGB", (400, 400), (80, 120, 180))
    draw = ImageDraw.Draw(img)
    for i in range(0, 400, 20):
        draw.line([(i, 0), (400 - i, 400)], fill=(i % 255, 90, 210), width=2)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_validate_source_url_blocks_ipv4_mapped_ipv6_ssrf() -> None:
    with pytest.raises(SecurityViolationError, match="SSRF violation"):
        validate_source_url("https://[::ffff:127.0.0.1]/feed.json", resolve_dns=True)

    with pytest.raises(SecurityViolationError, match="SSRF violation"):
        validate_source_url("https://[::ffff:169.254.169.254]/latest/meta-data", resolve_dns=True)


@pytest.mark.asyncio
async def test_source_http_client_resolves_relative_redirect_and_blocks_chain() -> None:
    calls: list[str] = []

    async def relative_redirect_handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if request.url.path == "/old-feed.json":
            return httpx.Response(302, headers={"Location": "/v2/feed.json"}, request=request)
        return httpx.Response(200, json={"products": []}, request=request)

    client = SourceHttpClient(
        allowed_hostnames=["partner.example"],
        allow_redirects=True,
        resolve_dns=False,
        transport=httpx.MockTransport(relative_redirect_handler),
    )
    data, resp = await client.get_json("https://partner.example/old-feed.json")
    assert resp.status_code == 200
    assert data == {"products": []}
    assert calls == [
        "https://partner.example/old-feed.json",
        "https://partner.example/v2/feed.json",
    ]
    await client.close()

    async def chain_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "/next.json"}, request=request)

    chain_client = SourceHttpClient(
        allowed_hostnames=["partner.example"],
        allow_redirects=True,
        resolve_dns=False,
        transport=httpx.MockTransport(chain_handler),
    )
    with pytest.raises(SecurityViolationError, match="maximum hop count"):
        await chain_client.get_response("https://partner.example/start.json")
    await chain_client.close()


@pytest.mark.asyncio
async def test_authorized_feed_encodes_cursor_and_reports_unhealthy_status() -> None:
    seen_url: str = ""

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal seen_url
        seen_url = str(request.url)
        if request.url.path == "/health":
            return httpx.Response(503, content=b"unavailable", request=request)
        return httpx.Response(200, json={"products": [], "next_cursor": None}, request=request)

    http_client = SourceHttpClient(
        allowed_hostnames=["partner.example"],
        resolve_dns=False,
        transport=httpx.MockTransport(handler),
    )
    adapter = AuthorizedHttpFeedAdapter(
        config=SourceConfig(source_slug="partner-x", name="Partner X"),
        feed_url="https://partner.example/feed.json",
        http_client=http_client,
    )
    await adapter.fetch_page(cursor="abc&admin=1+2", limit=50)
    assert "cursor=abc%26admin%3D1%2B2" in seen_url

    adapter.feed_url = "https://partner.example/health"
    health = await adapter.health_check()
    assert health.state == SourceHealthState.DEGRADED
    assert health.message == "Remote feed returned HTTP 503"
    await adapter.close()


@pytest.mark.asyncio
async def test_media_complete_cleans_orphan_final_object_and_delete_emits_deferred_metric() -> None:
    user_id = uuid4()
    upload_id = uuid4()
    image_id = uuid4()
    now = datetime.now(UTC)

    upload = MediaUpload(
        id=upload_id,
        image_id=image_id,
        user_id=user_id,
        purpose="PROFILE_PHOTO",
        status="PENDING_UPLOAD",
        quarantine_key="q/key.jpg",
        final_key="f/key.webp",
        declared_content_type="image/jpeg",
        declared_size_bytes=50000,
        min_size_bytes=1024,
        max_size_bytes=10_000_000,
        created_at=now,
        expires_at=now + timedelta(minutes=10),
    )

    repo = MagicMock()
    repo.get_upload = AsyncMock(return_value=upload)
    repo.update_upload_status = AsyncMock()
    repo.create_user_media = AsyncMock(side_effect=RuntimeError("db down"))

    storage = MagicMock()
    storage.exists.return_value = True
    storage.get.return_value = _jpeg_bytes()
    storage.put = MagicMock()
    storage.delete = MagicMock()

    service = MediaUploadService(repo, storage)
    with pytest.raises(RuntimeError, match="db down"):
        await service.complete(user_id=user_id, upload_id=upload_id)

    storage.delete.assert_called_once_with("f/key.webp")

    # Deferred deletion metric when storage delete fails
    media = UserMedia(
        id=image_id,
        user_id=user_id,
        purpose="PROFILE_PHOTO",
        status="AVAILABLE",
        storage_bucket="fashx-media",
        storage_key="f/key.webp",
        content_type="image/webp",
        size_bytes=1000,
        width=400,
        height=400,
        sha256_original="a" * 64,
        sha256_normalized="b" * 64,
        created_at=now,
        updated_at=now,
    )
    repo.get_user_media = AsyncMock(return_value=media)
    repo.mark_media_deletion_pending = AsyncMock()
    repo.mark_media_deleted = AsyncMock()
    storage.delete = MagicMock(side_effect=RuntimeError("s3 unavailable"))

    with patch("fashx.media.service.emit_metric") as mock_metric:
        resp = await service.delete_media(user_id=user_id, image_id=image_id)

    assert resp.status == "DELETION_PENDING"
    repo.mark_media_deleted.assert_not_called()
    mock_metric.assert_called_once()
    assert mock_metric.call_args.args[0] == "MediaDeletionDeferred"


@pytest.mark.asyncio
async def test_due_schedules_skip_paused_or_uncleared_sources(session_factory) -> None:
    now = datetime.now(UTC)
    past = now - timedelta(minutes=10)

    async with session_factory() as session:
        merchant = Merchant(name=f"M-{uuid4().hex[:6]}", merchant_type="direct_brand")
        session.add(merchant)
        await session.flush()

        cleared_src = CatalogSource(
            merchant_id=merchant.id,
            slug=f"cleared-{uuid4().hex[:6]}",
            name="Cleared",
            kind="feed_url",
            status="cleared",
            is_enabled=True,
            operational_status="ENABLED",
            rights_display=True,
            rights_tryon=True,
            image_policy="mirror",
        )
        paused_src = CatalogSource(
            merchant_id=merchant.id,
            slug=f"paused-{uuid4().hex[:6]}",
            name="Paused",
            kind="feed_url",
            status="cleared",
            is_enabled=True,
            operational_status="PAUSED",
            rights_display=True,
            rights_tryon=True,
            image_policy="mirror",
        )
        uncleared_src = CatalogSource(
            merchant_id=merchant.id,
            slug=f"pending-{uuid4().hex[:6]}",
            name="Pending",
            kind="feed_url",
            status="pending",
            is_enabled=True,
            operational_status="ENABLED",
            rights_display=False,
            rights_tryon=False,
            image_policy="mirror",
        )
        session.add_all([cleared_src, paused_src, uncleared_src])
        await session.flush()

        for src in (cleared_src, paused_src, uncleared_src):
            session.add(
                CatalogSourceSchedule(
                    source_id=src.id,
                    merchant_id=merchant.id,
                    enabled=True,
                    interval_minutes=30,
                    next_run_at=past,
                )
            )
        await session.commit()

        due = await SyncScheduleService(session).get_due_schedules(current_time=now)
        assert [s.source_id for s in due] == [cleared_src.id]


@pytest.mark.asyncio
async def test_execute_catalog_source_sync_rejects_non_csv_and_closes_http_adapter(
    session_factory,
    tmp_path: Path,
) -> None:
    secret_file = tmp_path / "notes.txt"
    secret_file.write_text("not a csv", encoding="utf-8")

    async with session_factory() as session:
        merchant = Merchant(name=f"M-{uuid4().hex[:6]}", merchant_type="direct_brand")
        session.add(merchant)
        await session.flush()

        file_src = CatalogSource(
            merchant_id=merchant.id,
            slug=f"file-{uuid4().hex[:6]}",
            name="File Drop",
            kind="file_drop",
            status="cleared",
            is_enabled=True,
            operational_status="ENABLED",
            authorization_reference=str(secret_file),
            rights_display=True,
            rights_tryon=False,
            image_policy="mirror",
        )
        http_src = CatalogSource(
            merchant_id=merchant.id,
            slug=f"http-{uuid4().hex[:6]}",
            name="HTTP Feed",
            kind="feed_url",
            status="cleared",
            is_enabled=True,
            operational_status="ENABLED",
            authorization_reference="https://partner.example/feed.json",
            rights_display=True,
            rights_tryon=False,
            image_policy="mirror",
        )
        session.add_all([file_src, http_src])
        await session.commit()

        file_src_id = file_src.id
        http_src_id = http_src.id

    res_file = await execute_catalog_source_sync(
        session_factory,
        file_src_id,
        apply=False,
        adapter_registry=AdapterRegistry(),
    )
    assert res_file["status"] == "failed"
    assert ".csv" in res_file["error"]

    fake_adapter = MagicMock()
    fake_adapter.close = AsyncMock()
    with (
        patch(
            "fashx.catalog.acquisition.adapters.authorized_http_feed.AuthorizedHttpFeedAdapter",
            return_value=fake_adapter,
        ),
        patch(
            "fashx.catalog.acquisition.automation_service.CatalogSyncEngine.execute_sync",
            new=AsyncMock(side_effect=RuntimeError("boom")),
        ),
    ):
        res_http = await execute_catalog_source_sync(
            session_factory,
            http_src_id,
            apply=False,
            adapter_registry=AdapterRegistry(),
        )
    assert res_http["status"] == "failed"
    fake_adapter.close.assert_awaited_once()
