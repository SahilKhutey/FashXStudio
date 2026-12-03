#!/usr/bin/env bash
set -euo pipefail

echo "Scanning Python dependencies with pip-audit..."
python -m pip_audit

echo "Scanning mobile dependencies with npm audit..."
(cd mobile && npm audit)

echo "Dependency scans completed."
