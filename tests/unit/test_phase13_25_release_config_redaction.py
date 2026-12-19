"""Phase 13.25 regression tests ensuring release_config errors never leak DB/Redis credentials."""

from __future__ import annotations

import pytest

from fashx.core.release_config import ReleaseConfig, validate_release_config


def test_release_config_errors_redact_database_and_redis_credentials() -> None:
    bad_db = ReleaseConfig(
        app_env="production",
        auth_mode="jwks",
        database_url="sqlite:///super-secret-password.db",
        redis_url="rediss://:redis-secret@cache.internal:6379/0",
        storage_backend="s3",
        tryon_provider="fashn_api",
        cors_origins=["https://portal.fashxstudio.com"],
        debug=False,
    )
    with pytest.raises(ValueError) as db_exc:
        validate_release_config(bad_db)
    assert "super-secret-password" not in str(db_exc.value)
    assert "sqlite" in str(db_exc.value)

    bad_redis = ReleaseConfig(
        app_env="production",
        auth_mode="jwks",
        database_url="postgresql+asyncpg://u:db-secret@db.internal:5432/fashx",
        redis_url="redis://:redis-secret-token@cache.internal:6379/0",
        storage_backend="s3",
        tryon_provider="fashn_api",
        cors_origins=["https://portal.fashxstudio.com"],
        debug=False,
    )
    with pytest.raises(ValueError) as redis_exc:
        validate_release_config(bad_redis)
    assert "redis-secret-token" not in str(redis_exc.value)
    assert "redis" in str(redis_exc.value)
