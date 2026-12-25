from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from fashx.core.release_config import validate_release_config
from fashx.core.settings import Settings
from fashx.workers.queue_config import TASK_QUEUES

REPO_ROOT = Path(__file__).resolve().parents[2]
TASK_DEFS_DIR = REPO_ROOT / "infra" / "aws" / "ecs" / "task-definitions"
TF_DIR = REPO_ROOT / "infra" / "aws" / "terraform"


def _load_task_def(name: str) -> dict[str, object]:
    raw = (TASK_DEFS_DIR / name).read_text(encoding="utf-8")
    return json.loads(raw)  # type: ignore[no-any-return]


@pytest.mark.parametrize("env_suffix", ["staging", "production"])
def test_ecs_workers_consume_all_declared_celery_queues(env_suffix: str) -> None:
    declared = {q.name for q in TASK_QUEUES}
    consumed: set[str] = set()
    for role in ("tryon", "ingest"):
        td = _load_task_def(f"{role}-{env_suffix}.json")
        containers = td["containerDefinitions"]
        assert isinstance(containers, list)
        cmd = containers[0]["command"]
        for arg in cmd:
            if isinstance(arg, str) and arg.startswith("--queues="):
                consumed.update(q.strip() for q in arg.split("=", 1)[1].split(",") if q.strip())
    assert declared <= consumed, f"Unconsumed Celery queues in {env_suffix}: {declared - consumed}"


@pytest.mark.parametrize(
    "filename",
    ["beat-staging.json", "beat-production.json", "beat.json.template"],
)
def test_ecs_beat_uses_writable_schedule_path(filename: str) -> None:
    td = _load_task_def(filename)
    containers = td["containerDefinitions"]
    assert isinstance(containers, list)
    cmd = containers[0]["command"]
    assert "--schedule=/tmp/celerybeat-schedule" in cmd


def test_ecs_log_groups_declared_in_terraform_observability() -> None:
    obs_tf = (TF_DIR / "modules" / "observability" / "main.tf").read_text(encoding="utf-8")
    match = re.search(r"toset\(\[([^\]]+)\]\)", obs_tf)
    assert match is not None, "Expected service log group toset([...]) in observability/main.tf"
    declared_services = set(re.findall(r'"([^"]+)"', match.group(1)))
    assert "/fashx/${var.environment}/${each.key}" in obs_tf

    for path in sorted(TASK_DEFS_DIR.glob("*-staging.json")) + sorted(
        TASK_DEFS_DIR.glob("*-production.json")
    ):
        td = json.loads(path.read_text(encoding="utf-8"))
        containers = td["containerDefinitions"]
        log_group = containers[0]["logConfiguration"]["options"]["awslogs-group"]
        service_key = log_group.rsplit("/", 1)[-1]
        assert service_key in declared_services, f"{path.name} log group {log_group} missing in TF"


def test_rds_module_does_not_preload_pgvector_library() -> None:
    rds_tf = (TF_DIR / "modules" / "rds" / "main.tf").read_text(encoding="utf-8")
    assert "shared_preload_libraries" not in rds_tf
    assert 'value = "vector"' not in rds_tf


def test_ecs_alb_supports_optional_tls_https_listener() -> None:
    ecs_tf = (TF_DIR / "modules" / "ecs" / "main.tf").read_text(encoding="utf-8")
    ecs_vars = (TF_DIR / "modules" / "ecs" / "variables.tf").read_text(encoding="utf-8")
    assert 'variable "certificate_arn"' in ecs_vars
    assert 'resource "aws_lb_listener" "https"' in ecs_tf
    assert 'ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"' in ecs_tf
    assert 'status_code = "HTTP_301"' in ecs_tf
    for env_name in ("staging", "prod"):
        env_tf = (TF_DIR / "environments" / env_name / "main.tf").read_text(encoding="utf-8")
        assert "certificate_arn        = var.certificate_arn" in env_tf


@pytest.mark.parametrize("env_name", ["dev", "staging", "prod"])
def test_terraform_envs_urlencode_rds_master_password(env_name: str) -> None:
    env_tf = (TF_DIR / "environments" / env_name / "main.tf").read_text(encoding="utf-8")
    assert "urlencode(module.rds.db_master_password)" in env_tf


@pytest.mark.parametrize(
    ("filename", "env_overrides"),
    [
        (
            "api-staging.json",
            {
                "DATABASE_URL": "postgresql+asyncpg://u:p@db.internal:5432/fashx_staging",
                "REDIS_URL": "rediss://:tok@redis.internal:6379/0",
                "AUTH_JWKS_URL": "https://example.supabase.co/auth/v1/.well-known/jwks.json",
                "AUTH_ISSUER": "https://example.supabase.co/auth/v1",
            },
        ),
        (
            "api-production.json",
            {
                "DATABASE_URL": "postgresql+asyncpg://u:p@db.internal:5432/fashx_prod",
                "REDIS_URL": "rediss://:tok@redis.internal:6379/0",
                "AUTH_JWKS_URL": "https://example.supabase.co/auth/v1/.well-known/jwks.json",
                "AUTH_ISSUER": "https://example.supabase.co/auth/v1",
                "FASHN_API_KEY": "test-fashn-key",
            },
        ),
    ],
)
def test_api_ecs_task_defs_pass_settings_and_release_config(
    filename: str, env_overrides: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    td = _load_task_def(filename)
    containers = td["containerDefinitions"]
    assert isinstance(containers, list)
    env_list = containers[0]["environment"]
    for item in env_list:
        val = str(item["value"]).replace("${ACCOUNT_ID}", "123456789012")
        monkeypatch.setenv(item["name"], val)
    for k, v in env_overrides.items():
        monkeypatch.setenv(k, v)

    settings = Settings()
    validate_release_config(settings.to_release_config())
