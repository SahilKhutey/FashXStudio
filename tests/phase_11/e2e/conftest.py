from __future__ import annotations

import pytest

from tests.phase_11.e2e.config import E2ESettings, load_e2e_settings


@pytest.fixture
def e2e_settings() -> E2ESettings:
    try:
        return load_e2e_settings()
    except RuntimeError as exc:
        pytest.skip(str(exc))
