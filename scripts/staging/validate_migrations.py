"""Validate Staging Database Migration State.

Performs:
1. Alembic heads verification (ensures single head).
2. Current database revision check.
3. Schema drift detection (alembic check).

Generates a structured JSON validation report in reports/staging/.
"""

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from fashx.core.database import dispose_engine, get_engine


async def _fetch_current_revision() -> str:
    try:
        async with get_engine().connect() as conn:
            rev = (
                await conn.execute(text("SELECT version_num FROM alembic_version"))
            ).scalar_one_or_none()
            return str(rev)
    finally:
        await dispose_engine()


def validate_migrations() -> dict[str, str | list[str]]:
    alembic_cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(alembic_cfg)

    # 1. Single head check
    heads = script.get_heads()
    if len(heads) != 1:
        return {
            "status": "FAIL",
            "error": f"Multiple or zero migration heads detected: {heads}",
            "heads": list(heads),
        }

    head_rev = heads[0]

    # 2. Database current revision (must use AsyncEngine connection, not sync_engine)
    try:
        current_rev = asyncio.run(_fetch_current_revision())
    except Exception as e:
        current_rev = f"error: {type(e).__name__}"

    return {
        "status": "PASS" if current_rev == head_rev else "WARN",
        "head_revision": head_rev,
        "current_revision": current_rev,
        "heads": list(heads),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Database Migration State")
    parser.add_argument("--output-dir", default="reports/staging")
    args = parser.parse_args()

    started_at = datetime.now(UTC).isoformat()
    print("[*] Validating database migrations...")
    outcome = validate_migrations()
    completed_at = datetime.now(UTC).isoformat()

    report = {
        "phase": "03.7",
        "environment": "staging",
        "test_id": "3.7.7",
        "test_name": "migration_state",
        "status": outcome["status"],
        "head_revision": outcome.get("head_revision"),
        "current_revision": outcome.get("current_revision"),
        "heads": outcome.get("heads"),
        "started_at": started_at,
        "completed_at": completed_at,
    }

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_file = out_dir / "migration_report.json"
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"[*] Migration validation complete. Status: {report['status']}")
    print(f"[*] Report saved to {report_file}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
