#!/usr/bin/env bash
set -euo pipefail

if ! command -v gitleaks >/dev/null 2>&1; then
    echo "Gitleaks is not installed."
    exit 1
fi

gitleaks detect --source . --redact --no-banner
echo "Secret scan completed."
