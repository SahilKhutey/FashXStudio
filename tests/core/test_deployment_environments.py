"""Tests for FashXStudio multi-environment deployment configurations.

Validates that environment invariants, IAM task role configurations,
TLS certificate requirements, and release gates are enforced across
development, staging, and production.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from fashx.core.release_config import validate_release_config
from fashx.core.settings import Settings


def staging_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "env": "staging",
        "app_env": "staging",
        "repo_backend": "sql",
        "storage_backend": "s3",
        "s3_bucket": "fashx-staging-private-test",
        "s3_use_iam_role": True,
        "auth_mode": "jwks",
        "auth_issuer": "https://auth-staging.example.com",
        "auth_audience": "fashx-api",
        "auth_jwks_url": "https://auth-staging.example.com/.well-known/jwks.json",
        "database_url": "postgresql+asyncpg://test:test@localhost:5432/fashx_staging",
        "redis_url": "rediss://localhost:6379/0",
        "readiness_requires_database": True,
        "db_ssl_ca_file": "/tmp/test-rds-ca.pem",
        "cors_origins": ["https://staging.example.com"],
        "tryon_provider": "mock",
        "enable_b2b": False,
        "privacy_url": "https://example.com/privacy",
        "terms_url": "https://example.com/terms",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def prod_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "env": "prod",
        "app_env": "production",
        "repo_backend": "sql",
        "storage_backend": "s3",
        "s3_bucket": "fashx-prod-private-test",
        "s3_use_iam_role": True,
        "auth_mode": "jwks",
        "auth_issuer": "https://auth.example.com",
        "auth_audience": "fashx-api",
        "auth_jwks_url": "https://auth.example.com/.well-known/jwks.json",
        "database_url": "postgresql+asyncpg://prod_user:pass@db.internal:5432/fashx_prod",
        "redis_url": "rediss://:auth_token@redis.internal:6379/0",
        "readiness_requires_database": True,
        "db_ssl_ca_file": "/etc/ssl/certs/aws-rds-global-bundle.pem",
        "cors_origins": ["https://app.fashx.com"],
        "tryon_provider": "fashn_api",
        "fashn_api_key": "live-test-key",
        "enable_b2b": False,
        "privacy_url": "https://fashx.com/privacy",
        "terms_url": "https://fashx.com/terms",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_staging_configuration_is_valid() -> None:
    settings = staging_settings()
    assert settings.env == "staging"
    assert settings.app_env == "staging"
    assert settings.is_staging is True
    assert settings.is_hosted is True
    assert settings.db_ssl_ca_file == "/tmp/test-rds-ca.pem"
    assert settings.db_pool_timeout_s == 20


def test_staging_release_config_validation_passes() -> None:
    settings = staging_settings()
    validate_release_config(settings.to_release_config())


def test_staging_rejects_missing_s3_bucket() -> None:
    with pytest.raises(ValidationError, match="staging requires S3_BUCKET"):
        staging_settings(s3_bucket=None)


def test_staging_rejects_static_credentials_when_using_iam_role() -> None:
    with pytest.raises(
        ValidationError,
        match="Do not configure static S3 credentials when using ECS task roles",
    ):
        staging_settings(
            s3_use_iam_role=True,
            s3_access_key_id="AKIAEXAMPLESTATICKEY",
        )


def test_production_configuration_is_valid() -> None:
    settings = prod_settings()
    assert settings.env == "prod"
    assert settings.app_env == "production"
    assert settings.is_production is True
    assert settings.is_hosted is True
    assert settings.db_ssl_ca_file == "/etc/ssl/certs/aws-rds-global-bundle.pem"


def test_production_rejects_static_credentials_when_using_iam_role() -> None:
    with pytest.raises(
        ValidationError,
        match="Do not configure static S3 credentials when using ECS task roles",
    ):
        prod_settings(
            s3_use_iam_role=True,
            s3_access_key_id="AKIAEXAMPLESTATICKEY",
        )


def test_production_release_config_rejects_unencrypted_redis() -> None:
    settings = prod_settings(redis_url="redis://insecure.internal:6379/0")
    with pytest.raises(ValueError, match="requires TLS-encrypted Redis connection"):
        validate_release_config(settings.to_release_config())


def test_shared_development_configuration_is_valid() -> None:
    settings = Settings(
        _env_file=None,
        env="dev",
        app_env="development",
        repo_backend="sql",
        storage_backend="s3",
        s3_bucket="fashx-dev-private-test",
        s3_use_iam_role=True,
        auth_mode="jwks",
        auth_jwks_url="https://auth-dev.example.com/.well-known/jwks.json",
        tryon_provider="mock",
    )
    assert settings.env == "dev"
    assert settings.app_env == "development"
    assert settings.is_hosted is False


def test_env_and_app_env_consistency_enforced() -> None:
    with pytest.raises(ValidationError, match="requires APP_ENV="):
        Settings(_env_file=None, env="staging", app_env="development")

    with pytest.raises(ValidationError, match="requires APP_ENV="):
        Settings(_env_file=None, env="prod", app_env="staging")


def test_ecs_task_definitions_validate_against_settings_and_terraform(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    task_dir = root / "infra" / "aws" / "ecs" / "task-definitions"
    ecs_tf = (root / "infra" / "aws" / "terraform" / "modules" / "ecs" / "main.tf").read_text(
        encoding="utf-8"
    )
    secrets_tf = (root / "infra" / "aws" / "terraform" / "modules" / "secrets" / "main.tf").read_text(
        encoding="utf-8"
    )

    assert 'name = "fashx-${var.environment}-ecs-execution-role"' in ecs_tf
    assert 'name = "fashx-${var.environment}-ecs-task-role"' in ecs_tf
    assert "secretsmanager:GetSecretValue" in ecs_tf

    dummy_secrets = {
        "DATABASE_URL": "postgresql+asyncpg://u:p@rds.internal:5432/fashx",
        "REDIS_URL": "rediss://:tok@redis.internal:6379/0",
        "AUTH_JWKS_URL": "https://example.supabase.co/auth/v1/.well-known/jwks.json",
        "AUTH_ISSUER": "https://example.supabase.co/auth/v1",
        "FASHN_API_KEY": "test-fashn-key",
    }

    for env_suffix, tf_env in (("staging", "staging"), ("production", "prod")):
        for svc in ("api", "tryon", "ingest", "beat", "migration"):
            path = task_dir / f"{svc}-{env_suffix}.json"
            data = json.loads(path.read_text(encoding="utf-8").replace("${ACCOUNT_ID}", "123456789012"))
            assert data["executionRoleArn"].endswith(f":role/fashx-{tf_env}-ecs-execution-role"), path.name
            assert data["taskRoleArn"].endswith(f":role/fashx-{tf_env}-ecs-task-role"), path.name

            container = data["containerDefinitions"][0]
            env_map = {item["name"]: item["value"] for item in container["environment"]}
            for secret in container.get("secrets", []):
                sec_name = secret["name"]
                sec_arn = secret["valueFrom"]
                assert sec_name in dummy_secrets, f"Unexpected secret {sec_name} in {path.name}"
                sec_path = sec_arn.split(":secret:")[-1].replace(f"fashx/{tf_env}/", "")
                assert (
                    f'"fashx/${{var.environment}}/{sec_path}"' in secrets_tf
                ), f"Secret {sec_arn} missing from Terraform module"
                env_map[sec_name] = dummy_secrets[sec_name]

            if "REDIS_URL" not in env_map:
                env_map["REDIS_URL"] = dummy_secrets["REDIS_URL"]

            for key in set(env_map) | set(dummy_secrets):
                monkeypatch.delenv(key, raising=False)
            for key, value in env_map.items():
                monkeypatch.setenv(key, value)

            parsed = Settings(_env_file=None)
            if env_suffix == "production":
                assert parsed.app_env == "production"
                assert parsed.tryon_provider != "mock"
            else:
                assert parsed.app_env == "staging"
