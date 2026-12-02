from __future__ import annotations

import pytest

from fashx.core.settings import Settings
from fashx.main import create_app
from tests.phase_11.config import assert_not_production_database, load_test_settings


@pytest.mark.e2e
@pytest.mark.integration
def test_11_1_e2e_openapi_surface_covers_all_20_boundaries() -> None:
    """Verify all 20 Phase 11 integration boundaries are mounted on the FastAPI app."""
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    required_paths = {
        "/api/v1/merchant/me",
        "/api/v1/merchant/members",
        "/api/v1/admin/catalog/sources/{source_id}/permissions",
        "/api/v1/admin/catalog/ingestion-jobs",
        "/api/v1/admin/catalog/images/jobs",
        "/api/v1/admin/catalog/products/{product_id}/enrich",
        "/api/v1/search/products",
        "/api/v1/search/semantic",
        "/api/v1/account/provision",
        "/api/v1/profile/me",
        "/api/v1/me/consents",
        "/api/v1/media/uploads",
        "/api/v1/tryon/jobs",
        "/api/v1/tryon/jobs/{job_id}/result",
        "/api/v1/wardrobe/items",
        "/api/v1/merchant-offers/{offer_id}/outbound",
        "/api/v1/merchant/analytics/summary",
        "/api/v1/account/deletion-request",
        "/api/v1/account/deletion-status",
    }
    missing = required_paths - paths
    assert not missing, f"Missing Phase 11 OpenAPI routes: {sorted(missing)}"


@pytest.mark.e2e
@pytest.mark.security
def test_11_1_test_environment_guard_blocks_production(monkeypatch: pytest.MonkeyPatch) -> None:
    """Environment validator refuses production database URLs and missing staging/test config."""
    with pytest.raises(RuntimeError):
        assert_not_production_database("postgresql+asyncpg://user:pass@prod-db.example:5432/fashx")

    monkeypatch.setenv("FASHX_ENV", "test")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+asyncpg://fashx_test:pw@localhost:5432/fashx_test")
    monkeypatch.setenv("TEST_REDIS_URL", "redis://localhost:6379/1")
    monkeypatch.delenv("ALLOW_LIVE_VTO_TESTS", raising=False)

    cfg = load_test_settings()
    assert cfg.environment == "test"
    assert cfg.allow_live_provider is False
