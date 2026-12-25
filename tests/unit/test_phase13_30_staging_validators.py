from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from scripts.staging import validate_database, validate_migrations


def test_validate_migrations_main_exits_nonzero_on_warn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        validate_migrations,
        "validate_migrations",
        lambda: {
            "status": "WARN",
            "head_revision": "0065_phase10_merchant_analytics",
            "current_revision": "error: ConnectionRefusedError",
            "heads": ["0065_phase10_merchant_analytics"],
        },
    )
    monkeypatch.setattr(
        "sys.argv",
        ["validate_migrations.py", "--output-dir", str(tmp_path)],
    )
    assert validate_migrations.main() == 1


def test_validate_migrations_main_exits_zero_on_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        validate_migrations,
        "validate_migrations",
        lambda: {
            "status": "PASS",
            "head_revision": "0065_phase10_merchant_analytics",
            "current_revision": "0065_phase10_merchant_analytics",
            "heads": ["0065_phase10_merchant_analytics"],
        },
    )
    monkeypatch.setattr(
        "sys.argv",
        ["validate_migrations.py", "--output-dir", str(tmp_path)],
    )
    assert validate_migrations.main() == 0


def test_validate_migrations_uses_async_engine_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = "0065_phase10_merchant_analytics"

    mock_conn = AsyncMock()
    mock_conn.execute.return_value = mock_result

    mock_ctx = AsyncMock()
    mock_ctx.__aenter__.return_value = mock_conn
    mock_ctx.__aexit__.return_value = None

    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_ctx
    mock_engine.sync_engine.connect.side_effect = AssertionError(
        "sync_engine.connect() must not be called on AsyncEngine"
    )

    mock_dispose = AsyncMock()
    monkeypatch.setattr(validate_migrations, "get_engine", lambda: mock_engine)
    monkeypatch.setattr(validate_migrations, "dispose_engine", mock_dispose)

    outcome = validate_migrations.validate_migrations()
    assert outcome["status"] == "PASS"
    assert outcome["current_revision"] == outcome["head_revision"]
    mock_engine.connect.assert_called_once()
    mock_dispose.assert_awaited_once()


@pytest.mark.asyncio
async def test_validate_database_reports_warn_when_alembic_version_missing() -> None:
    class _FakeSession:
        async def __aenter__(self) -> _FakeSession:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def execute(self, stmt: Any) -> Any:
            sql = str(stmt)
            res = MagicMock()
            if "SELECT 1" in sql:
                res.scalar_one.return_value = 1
            elif "SELECT val FROM staging_validation" in sql:
                res.scalar_one.return_value = "staging-ok"
            elif "alembic_version" in sql:
                raise RuntimeError("UndefinedTableError")
            return res

    outcome = await validate_database.validate_database_operations(_FakeSession)
    assert outcome["overall"] == "WARN"
    steps = {s["step"]: s["status"] for s in outcome["steps"]}
    assert steps["schema_revision"] == "WARN"
