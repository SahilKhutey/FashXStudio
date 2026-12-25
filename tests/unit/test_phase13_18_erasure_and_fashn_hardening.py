"""Phase 13.18 regression tests for DPDP erasure retries and FASHN concurrency/SSRF guards."""

from __future__ import annotations

import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from PIL import Image

from fashx.application.erasure import execute_storage_erasure_task
from fashx.application.ports.tryon import TryOnError, TryOnRequest
from fashx.infrastructure.tryon.fashn_api import FashnApiAdapter
from fashx.integration.outbox import run_outbox_worker_once


def _tiny_png() -> bytes:
    img = Image.new("RGB", (256, 256), (120, 140, 160))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_execute_storage_erasure_task_raises_when_storage_fails() -> None:
    storage = MagicMock()
    storage.delete.side_effect = RuntimeError("s3 503")
    storage.delete_prefix.side_effect = RuntimeError("prefix timeout")

    with pytest.raises(RuntimeError, match="Storage erasure incomplete"):
        execute_storage_erasure_task(
            {"user_id": "u-1", "keys": ["a/b.jpg"], "prefix": "users/u-1/"},
            storage,
        )


@pytest.mark.asyncio
async def test_outbox_keeps_erasure_records_pending_on_storage_failure() -> None:
    rec_keys = SimpleNamespace(
        id="r1",
        topic="storage.delete_keys",
        payload={"keys": ["k1.jpg"]},
        published_at=None,
        attempts=0,
        next_attempt_at=None,
    )
    rec_prefix = SimpleNamespace(
        id="r2",
        topic="storage.purge_prefix",
        payload={"prefix": "users/u1/"},
        published_at=None,
        attempts=0,
        next_attempt_at=None,
    )
    scalars_result = MagicMock()
    scalars_result.all.return_value = [rec_keys, rec_prefix]
    session = MagicMock()
    session.scalars = AsyncMock(return_value=scalars_result)
    session.flush = AsyncMock()

    storage = MagicMock()
    storage.delete.side_effect = RuntimeError("transient s3 error")
    storage.delete_prefix.side_effect = RuntimeError("transient prefix error")

    processed = await run_outbox_worker_once(SimpleNamespace(session=session), storage)
    assert processed == 0
    assert rec_keys.published_at is None
    assert rec_prefix.published_at is None
    assert rec_keys.attempts == 1
    assert rec_prefix.attempts == 1
    assert rec_keys.next_attempt_at is not None
    assert rec_prefix.next_attempt_at is not None


def test_fashn_submit_enforces_concurrency_before_http_and_releases_on_error() -> None:
    http_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal http_calls
        http_calls += 1
        if http_calls == 1:
            return httpx.Response(500, text="server error")
        return httpx.Response(200, json={"id": "job-1"})

    client = httpx.Client(base_url="https://api.fashn.ai/v1", transport=httpx.MockTransport(handler))
    adapter = FashnApiAdapter(
        api_key="k",
        client=client,
        download_client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=_tiny_png()))),
        max_concurrent_predictions=1,
        sleep=lambda _: None,
    )
    req = TryOnRequest(person_jpeg=_tiny_png(), garment_jpeg=_tiny_png())

    # Failed HTTP submit releases slot so subsequent submit can proceed
    with pytest.raises(TryOnError):
        adapter.submit(req)
    assert adapter._concurrency.active_count == 0

    # Successful submit holds slot; 2nd concurrent submit is rejected BEFORE hitting HTTP
    assert adapter.submit(req) == "job-1"
    assert adapter._concurrency.active_count == 1
    with pytest.raises(TryOnError) as exc:
        adapter.submit(req)
    assert exc.value.code == "provider_unavailable"
    assert http_calls == 2
    adapter.close()


def test_fashn_handles_non_json_response_and_rejects_url_credentials_or_port() -> None:
    def html_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>Bad Gateway</html>")

    client = httpx.Client(base_url="https://api.fashn.ai/v1", transport=httpx.MockTransport(html_handler))
    adapter = FashnApiAdapter(
        api_key="k",
        client=client,
        download_client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=_tiny_png()))),
        sleep=lambda _: None,
    )
    req = TryOnRequest(person_jpeg=_tiny_png(), garment_jpeg=_tiny_png())
    with pytest.raises(TryOnError) as exc:
        adapter.submit(req)
    assert exc.value.code == "provider_invalid_response"
    assert exc.value.retryable is True
    assert adapter._concurrency.active_count == 0

    for bad_url in (
        "https://user:pass@cdn.fashn.ai/out.png",
        "https://cdn.fashn.ai:8443/out.png",
        "http://cdn.fashn.ai/out.png",
    ):
        with pytest.raises(TryOnError) as url_exc:
            adapter._download(bad_url)
        assert url_exc.value.code == "provider_bad_url"

    adapter.close()
