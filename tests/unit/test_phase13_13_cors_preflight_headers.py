from __future__ import annotations

from fastapi.testclient import TestClient

from fashx.core.settings import Settings
from fashx.main import create_app


def test_cors_preflight_allows_merchant_portal_tenant_and_widget_headers() -> None:
    origin = "https://portal.fashx.example"
    app = create_app(
        Settings(
            enable_b2b=False,
            enable_frozen=False,
            cors_origins=[origin],
        )
    )
    client = TestClient(app)

    for header in ("X-Merchant-ID", "X-Tenant-ID", "X-Widget-Session", "Accept"):
        resp = client.options(
            "/api/v1/merchant/dashboard/catalog",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": f"Authorization, Content-Type, {header}",
            },
        )
        assert resp.status_code == 200, f"CORS preflight failed for {header}: {resp.text}"
        allowed = {
            h.strip().lower()
            for h in resp.headers.get("access-control-allow-headers", "").split(",")
            if h.strip()
        }
        assert header.lower() in allowed
        assert "authorization" in allowed
