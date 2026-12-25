from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest

from scripts.release import smoke

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_smoke_accepts_actual_feed_response_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    responses: dict[str, dict[str, Any]] = {
        "/healthz/live": {"status": "ok"},
        "/healthz/ready": {"status": "ok"},
        "/api/v1/config": {
            "min_app_version": "0.1.0",
            "tryon_supported_categories": ["tops"],
        },
        "/api/v1/me": {"user_id": "00000000-0000-0000-0000-000000000001"},
        "/api/v1/feed?limit=20": {
            "items": [
                {
                    "garment_id": "00000000-0000-0000-0000-000000000002",
                    "price_minor": 149900,
                    "price_updated_at": "2026-12-25T00:00:00Z",
                }
            ]
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path + (f"?{request.url.query.decode()}" if request.url.query else "")
        body = responses.get(path)
        if body is None:
            return httpx.Response(404, json={"detail": "not found"})
        return httpx.Response(200, json=body)

    real_client = httpx.Client

    def fake_client(*args: Any, **kwargs: Any) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(smoke.httpx, "Client", fake_client)
    assert smoke.run_smoke_tests("https://staging-api.example.com", token="tok-123") is True


def test_smoke_fails_when_feed_item_missing_price_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    responses: dict[str, dict[str, Any]] = {
        "/healthz/live": {"status": "ok"},
        "/healthz/ready": {"status": "ok"},
        "/api/v1/config": {
            "min_app_version": "0.1.0",
            "tryon_supported_categories": ["tops"],
        },
        "/api/v1/me": {"user_id": "00000000-0000-0000-0000-000000000001"},
        "/api/v1/feed?limit=20": {"items": [{"garment_id": "abc"}]},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path + (f"?{request.url.query.decode()}" if request.url.query else "")
        return httpx.Response(200, json=responses[path])

    real_client = httpx.Client

    def fake_client(*args: Any, **kwargs: Any) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(smoke.httpx, "Client", fake_client)
    assert smoke.run_smoke_tests("https://staging-api.example.com", token="tok-123") is False


@pytest.mark.parametrize(
    "workflow",
    ["deploy-staging.yml", "deploy-production.yml", "deploy.yml"],
)
def test_deploy_workflows_declare_jq_args_before_filter(workflow: str) -> None:
    text = (REPO_ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    idx_filter = text.index("{($api_svc):")
    for var_flag in ("--arg api_svc", "--arg tryon_svc", "--arg ingest_svc", "--arg beat_svc"):
        assert text.index(var_flag) < idx_filter, f"{var_flag} appears after jq filter in {workflow}"
    assert 'if $api == "None" then "" else $api end' in text
