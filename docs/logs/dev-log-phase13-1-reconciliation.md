# Dev Log — Phase 13.1 MVP Reconciliation & P0 Engineering Stabilization

## Engineering Summary
- **CI/Cloud Parity:** Replaced `trivy-action@v0.28.0` (pointing at removed `setup-trivy@v0.2.1`) with `v0.36.0`, added `COPY packages ./packages` to `Dockerfile`, anchored `.gitignore` `/secrets/` so `infra/aws/terraform/modules/secrets/` is tracked by Git, and aligned Terraform IAM/Secrets Manager resources (`postgres/migration-url`, `auth/jwks-url`, `auth/issuer`, `fashn/api-key`) with ECS task definitions.
- **VTO Reliability & Privacy Parity:** Added `artifact_key` on `AcceptTryOnResult`, wired immediate dispatch + `vto.job.queued` outbox relay in `backend/fashx/integration/outbox.py`, and shared `_has_active_vto_consent` (`THIRD_PARTY_VTO_PROCESSING` / `body_photo` fallback) in `backend/fashx/tryon/application/process_job.py`.
- **Automated Catalog & Shopify Pipeline:** Created `backend/fashx/catalog/acquisition/automation_service.py` and `backend/fashx/commerce/shopify/webhook_processor.py`, routed Celery ingestion/webhook tasks in `backend/fashx/workers/app.py` and `queue_config.py`, and fixed active-status filtering in `list_feed_candidates`.
- **Shopper Mobile Flow & Schema Parity:** Added `tryon_supported` to search contracts/hydration, regenerated `openapi.json` and `mobile/src/api/schema.d.ts` (`openapi-typescript@7.13.0`), ported onboarding `/me` and profile fixes, fixed quiz payload, wired shopper photo upload in `app/tryon/capture.tsx`, supported signup OTP + password login on `(auth)/`, and consolidated `/products/[productId]` to `/garment/[id]`.

## Observed Local Verification Commands & Outputs
```text
.venv\Scripts\ruff.exe check .
All checks passed!

.venv\Scripts\mypy.exe .
Success: no issues found in 1895 source files

npx -y openapi-typescript@7.13.0 openapi.json -o <scratch>\schema.generated.d.ts
ExactEqual=True

python -m pytest tests -q -p no:cacheprovider -m "not frozen and not integration"
== 2678 passed, 9 skipped, 620 deselected, 10 warnings in 1414.23s (0:23:34) ==

python -m pytest tests -q -p no:cacheprovider -m "integration and not frozen" -rs
= 341 passed, 19 skipped, 2946 deselected, 1 xfailed, 4 warnings in 261.97s (0:04:21) =

mobile> npx tsc --noEmit (exit 0)
mobile> npx eslint . --max-warnings 0 (exit 0)
mobile> npx jest --ci --runInBand
Test Suites: 38 passed, 38 total
Tests:       249 passed, 249 total
mobile> npx expo-doctor
Running 21 checks on your project...
21/21 checks passed. No issues detected!
```

## Remaining Unverified Locally
- PostgreSQL / Alembic (`alembic upgrade head; downgrade -1; upgrade head; alembic check`), `pytest -m db`, `scripts/ci/local_gate.sh`, Docker build, AWS staging deploy, live Supabase JWKS, live `fashn_api` VTO inference, live merchant Shopify feeds, `merchant-portal/` frontend checks, and physical mobile device E2E runs.
