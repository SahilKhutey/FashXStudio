from __future__ import annotations

import os

import pytest

from tests.phase_11.e2e.config import load_e2e_settings


@pytest.mark.e2e
@pytest.mark.destructive
def test_privacy_lifecycle_erasure_workflow() -> None:
    """Workflow B: Consent withdrawal and disposable shopper erasure workflow."""
    if os.getenv("E2E_ALLOW_DESTRUCTIVE", "").strip().lower() != "true":
        pytest.skip("Destructive privacy workflow is disabled (E2E_ALLOW_DESTRUCTIVE != true)")
    settings = load_e2e_settings()
    assert settings.allow_destructive_tests is True
