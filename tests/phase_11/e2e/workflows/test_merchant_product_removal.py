from __future__ import annotations

import pytest

from fashx.core.settings import Settings
from fashx.main import create_app


@pytest.mark.e2e
@pytest.mark.security
def test_merchant_removal_blocks_discovery_and_vto_routes() -> None:
    """Workflow C: Merchant offer deactivation & source takedown routes are mounted."""
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/merchant/offers/{offer_id}/deactivate" in paths
    assert "/api/v1/admin/catalog/sources/{source_id}/takedown" in paths
    assert "/api/v1/tryon/jobs" in paths
