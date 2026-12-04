from __future__ import annotations

import os
import sys


def main() -> int:
    environment = os.getenv("FASHX_ENV", "development").strip().lower()
    debug = os.getenv("FASHX_DEBUG", "false").strip().lower()
    cors_origins = os.getenv("FASHX_CORS_ORIGINS", "")

    problems: list[str] = []
    if environment == "production":
        if debug in {"true", "1", "yes"}:
            problems.append("Debug mode must be disabled in production.")
        if "*" in cors_origins:
            problems.append("Wildcard CORS origin is not permitted in production.")

    if problems:
        for problem in problems:
            print(f"ERROR: {problem}", file=sys.stderr)
        return 1

    print(f"Security config check ok (environment={environment}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
