from __future__ import annotations

import ssl
from pathlib import Path
from unittest.mock import patch

from alembic.config import Config

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_PY = REPO_ROOT / "database" / "migrations" / "env.py"


def test_alembic_env_escapes_percent_in_database_url() -> None:
    encoded_url = "postgresql+asyncpg://fashx_app:abc%23%25%26%3Fdef@db.internal:5432/fashx_staging"
    cfg = Config()
    # Confirm raw ConfigParser would fail without escaping
    raw_cfg = Config()
    try:
        raw_cfg.set_main_option("sqlalchemy.url", encoded_url)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ConfigParser to reject raw '%' in sqlalchemy.url")

    cfg.set_main_option("sqlalchemy.url", encoded_url.replace("%", "%%"))
    assert cfg.get_main_option("sqlalchemy.url") == encoded_url

    source = ENV_PY.read_text(encoding="utf-8")
    assert 'settings.database_url.replace("%", "%%")' in source
    assert "create_async_engine(" in source
    assert "connect_args=_build_connect_args(settings.db_ssl_ca_file)" in source
    assert "async_engine_from_config" not in source


def test_alembic_env_ssl_connect_args_helper() -> None:
    source = ENV_PY.read_text(encoding="utf-8")
    ns: dict[str, object] = {"ssl": ssl, "Any": object}
    helper_src = source[source.index("def _build_connect_args") : source.index("def include_object")]
    exec(helper_src, ns)  # noqa: S102
    build_connect_args = ns["_build_connect_args"]
    assert callable(build_connect_args)
    assert build_connect_args(None) == {}
    assert build_connect_args("") == {}
    with patch.object(ssl, "create_default_context", return_value="mock-ctx") as mock_ctx:
        assert build_connect_args("/etc/ssl/certs/aws-rds-global-bundle.pem") == {
            "ssl": "mock-ctx"
        }
        mock_ctx.assert_called_once_with(cafile="/etc/ssl/certs/aws-rds-global-bundle.pem")
