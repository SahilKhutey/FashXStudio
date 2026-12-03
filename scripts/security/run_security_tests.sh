#!/usr/bin/env bash
set -euo pipefail

echo "FashXStudio Phase 11.3 Security Tests"

if [[ "${FASHX_ENV:-}" == "production" ]]; then
    echo "Refusing to run active security tests in production."
    exit 1
fi

python -m pytest tests/security/phase_11/ -m "security and not destructive and not rate_limit" -v
echo "Phase 11.3 non-destructive security test groups completed."
