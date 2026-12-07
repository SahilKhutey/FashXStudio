# Dev Log — Phase 13.2 Shopper Fit Intelligence, Multi-Provider Identity & Upload Resilience

## Engineering Summary
- **Backend Identity Parity:** Extended `Principal` (`backend/fashx/security/deps.py`) with `issuer: str | None = None` populated from `claims.issuer` and threaded `_provider_for(principal)` through `/api/v1/account/*` (`router.py`, `service.py`) so Supabase JWKS issuers match `AuthIdentity.issuer` and `IdentityAccount.provider`.
- **Shopper Fit Intelligence on Mobile:** Mounted `/fit-profile` (`mobile/app/fit-profile/index.tsx`), exposed `fit_recommendation_processing` consent & `CM`/`IN` preferred unit switches in `FitProfileScreen.tsx`, connected `FitRecommendationCard` + feedback + fit-profile recovery inside `mobile/app/garment/[id].tsx`.
- **Upload Auth Resilience & Settings Portrait Recovery:** Added Supabase 401 refresh-once retry in `uploadPhoto` (`mobile/src/lib/upload.ts`), allowed standalone portrait upload in `mobile/app/tryon/capture.tsx`, and fixed Settings `"Retake Portrait"` / `"Upload Reference Portrait"` destinations from `/onboarding/capture` (which redirected completed users back to feed) to `/tryon/capture`.

## Observed Local Verification Commands & Outputs
```text
.venv\Scripts\ruff.exe check .
All checks passed!

.venv\Scripts\mypy.exe .
Success: no issues found in 1896 source files

python -m bandit -r backend/fashx -ll -ii
No issues identified. (Total lines of code: 90792)

OpenAPIExact=True (matches committed openapi.json & schema.d.ts)

python -m pytest tests/account tests/security tests/unit/fit tests/unit/profile tests/phase_11 tests/phase_12 tests/integration/test_erasure.py -q -p no:cacheprovider -m "not frozen" -rs
===== 233 passed, 15 skipped, 1 xfailed, 3 warnings in 193.05s (0:03:13) ======

mobile> npx tsc --noEmit (exit 0)
mobile> npx eslint . --max-warnings 0 (exit 0)
mobile> npx jest --ci --runInBand
Test Suites: 39 passed, 39 total
Tests:       254 passed, 254 total
mobile> npx expo export --platform android --output-dir <scratch>\expo-android-export-13-2
Android Bundled 16027ms node_modules\expo-router\entry.js (1656 modules)
mobile> npx expo-doctor
Running 21 checks on your project...
21/21 checks passed. No issues detected!
```

## Remaining Unverified Locally (`AGENTS.md` Rule 14)
- Full 2,687-item non-integration backend suite was not re-run after Phase 13.2 edits (ran 249 targeted tests across affected auth, fit, profile, security, erasure, and phase suites cleanly; prior Phase 13.1 full run exited 0 on 2,678 passed / 9 skipped + 341 integration passed / 19 skipped / 1 xfailed).
- PostgreSQL / Alembic (`-m db`, `upgrade/downgrade/check`, `scripts/ci/local_gate.sh`), Docker build, live AWS deploy, live Supabase JWKS tenant, live `fashn_api` VTO inference, signed merchant Shopify feeds, `merchant-portal/`, and physical device walkthroughs remain unverified locally.
