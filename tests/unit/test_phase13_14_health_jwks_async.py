from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from fashx.health.router import _get_jwks_client, check_jwks_dependency


@pytest.mark.asyncio
async def test_check_jwks_dependency_caches_client_and_handles_modes() -> None:
    _get_jwks_client.cache_clear()

    assert await check_jwks_dependency("local", None) is True
    assert await check_jwks_dependency("jwks", None) is False

    fake_client = MagicMock()
    fake_client.get_signing_keys.return_value = [object()]

    with patch("jwt.PyJWKClient", return_value=fake_client) as mock_cls:
        url = "https://auth.example.com/.well-known/jwks.json"
        assert await check_jwks_dependency("jwks", url) is True
        assert await check_jwks_dependency("jwks", url) is True
        assert mock_cls.call_count == 1
        assert fake_client.get_signing_keys.call_count == 2

    fake_client.get_signing_keys.side_effect = RuntimeError("network down")
    assert await check_jwks_dependency("jwks", url) is False
    _get_jwks_client.cache_clear()
