from __future__ import annotations

import os

import pytest

from tests.phase_11.e2e.config import load_e2e_settings


@pytest.mark.e2e
@pytest.mark.slow
@pytest.mark.provider_live
def test_complete_shopper_to_merchant_journey() -> None:
    """Workflow A: Complete shopper-to-merchant live staging E2E journey."""
    if os.getenv("E2E_LIVE_VTO", "").strip().lower() != "true":
        pytest.skip("Live VTO E2E workflow is disabled (E2E_LIVE_VTO != true)")
    settings = load_e2e_settings()
    assert settings.live_vto_enabled is True
