# Task Log — Phase 13.29: CI Unblock & Branch Reconciliation Prep

- **Date:** 2026-12-25
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `a621807` (Phases 13.6–13.27) + Phase 13.28 working tree changes

## Changes Made
1. **Python Dependency Security Remediation (`pyproject.toml`, `.venv`):**
   - Upgraded `.venv` packages: `pytest==9.0.3`, `pytest-asyncio==1.5.0` (required after `pip` flagged `pytest-asyncio 1.2.0 requires pytest<9,>=8.2`), `dnspython>=2.9.2` (`2.9.2`), and `filelock>=4.3.0` (`4.7.0`).
   - Updated `pyproject.toml`: added `"dnspython>=2.9.2"` to `[project].dependencies`; bumped `pytest==8.4.2` -> `pytest==9.0.3` and `pytest-asyncio==1.2.0` -> `pytest-asyncio==1.5.0` in both `[project.optional-dependencies].dev` and `[dependency-groups].dev`.
   - Did not add `--ignore-vuln` or `continue-on-error` to `.github/workflows/ci.yml`.
2. **`merchant-portal/` Packaging, ESLint, Gitignore & CI Job:**
   - Added `merchant-portal/eslint.config.js` (flat config with `@eslint/js`, `typescript-eslint`, `eslint-plugin-react-hooks`, `globals`).
   - Installed `eslint@^9.0.0`, `@eslint/js@^9.0.0`, `typescript-eslint@^8.0.0`, `eslint-plugin-react-hooks@^5.0.0`, `globals@^15.0.0` as `devDependencies` and generated `merchant-portal/package-lock.json`.
   - Added `*.tsbuildinfo` to `.gitignore`.
   - Added `merchant-portal` job to `.github/workflows/ci.yml` (`npm ci`, `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`).
3. **Branch Reconciliation:**
   - Committed Phase 13.28 + Phase 13.29 on `feat/phase13-mvp-reconciliation` and merged `origin/main` (`94ca7fc`, PR #35–#39 merge commits; 0 unique code lines vs `2f17183`) via `--no-ff` with no rebase or force-push.

## Exact Verification Outputs
- `.venv\Scripts\python.exe -m pip check`: `No broken requirements found.` (exit `0`)
- `.venv\Scripts\python.exe -m pip_audit --desc off` (exit `1`):
  - Before upgrades (`--desc on`): `Found 34 known vulnerabilities in 4 packages` (`dnspython 2.9.0`, `filelock 4.2.4`, `pillow 13.0.0`, `pytest 8.4.2`).
  - After upgrades: `Found 1 known vulnerability in 1 package` — `pillow 13.0.0` (`CVE-2026-137940`, no fix version; `pip index versions pillow` shows `LATEST: 13.0.0`; zero `ImageMath` references across `backend/`, `packages/`, `tests/`).
- `C:\Program Files\Git\bin\bash.exe -n infra/aws/scripts/validate_environment.sh`: `bash_n=0`
- `.venv\Scripts\python.exe scripts/docs_lint.py`: `docs lint ok` (`docs_lint=0`)
- `.venv\Scripts\ruff.exe check .`: `All checks passed!` (`ruff=0`)
- `.venv\Scripts\python.exe -m bandit -r backend/fashx -ll -ii -q`: `bandit=0`
- `.venv\Scripts\mypy.exe .`: `Success: no issues found in 1917 source files` (exit `0`)
- `npm --prefix merchant-portal ci --no-audit --no-fund`: `added 215 packages in 4s` (exit `0`; note `npm warn deprecated eslint@9.39.5`)
- `merchant-portal` verification after `npm ci`: `typecheck=0`, `lint=0`, `test=0` (`Test Files  2 passed (2)`, `Tests  6 passed (6)`), `build=0` (`105 modules transformed`, `dist/assets/index-DBaWwa3O.js   334.16 kB │ gzip: 103.29 kB`, `built in 1.26s`).
- `python -m pytest tests/unit/test_phase13_28_merchant_memberships.py tests/unit/test_phase13_27_worker_feed_fit_hardening.py tests/unit/test_phase13_26_budget_and_buy_click.py tests/security/test_routes_snapshot.py -q -p no:cacheprovider` (system Python `pytest 9.1.1`, `asyncio-1.4.0`): 17/17 Phase 13.26–13.28 unit tests passed; `test_global_app_routes_match_snapshot_no_leak` failed because `tests/conftest.py` sets `FASHX_ENABLE_FROZEN=1` unless `"not frozen"` is passed.
- `python -m pytest tests/security/test_routes_snapshot.py -q -p no:cacheprovider -m "not frozen"`: `2 passed, 2 warnings in 9.74s` (`snapshot_not_frozen=0`).
- `.venv\Scripts\python.exe -m pytest ...` failed collection with `ModuleNotFoundError: No module named 'jsonschema'` (pre-existing stale `.venv` install).

## Still Unverified / Remaining Gates
- `gh` CLI is not authenticated locally; push to `origin/feat/phase13-mvp-reconciliation`, open-PR check, and full GitHub Actions CI (including `pgvector/pgvector:pg16`, Redis 7, `alembic upgrade/downgrade/upgrade/check`, `-m db` with zero skips, and `merchant-portal` CI job) await founder push/PR.
- Local Docker, Postgres, Redis, Terraform, AWS CLI, and EAS CLI are absent; `scripts/ci/local_gate.sh` cannot run locally.
- `pillow 13.0.0` (`CVE-2026-137940`) awaits an upstream Pillow release with a fix.
- `eslint@9.39.5` deprecation warning can be upgraded to ESLint 10 once plugin peers align.
- Live AWS staging, Supabase JWKS, `FASHN_API_KEY`, signed merchant catalog feed, and physical Android/iOS testing remain pending.
