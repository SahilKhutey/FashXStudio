# FashXStudio — Phase 13.1 MVP Engineering Baseline Report

- **Date:** 2026-12-07
- **Working Branch:** `feat/phase13-mvp-reconciliation`
- **Branch Base:** `2f17183` (`origin/feat/phase04.5-photo-upload`)
- **Release Gate Posture:** **HOLD** (Software stabilization implemented locally; Postgres, cloud deployment, live VTO, signed merchant pilot, and physical device evidence remain unverified per `AGENTS.md` Rule 14 and `docs/release/gates.md`)

---

## 1. Branch Reconciliation Summary

| Branch | Head Commit | Disposition on `feat/phase13-mvp-reconciliation` | Finding |
|:---|:---|:---|:---|
| `origin/main` | `94ca7fc0` | Superseded as clean ancestor (`545ea8c` merge base) | `git diff --stat HEAD origin/main` at branch start showed `origin/main` introduced no file changes absent from `2f17183` (note: local `main` was behind at `050b504`). |
| `origin/feat/phase04.5-photo-upload` | `2f17183` | Direct parent branch | Preserved PRs #35–#39 plus three Phase 12 operator control-plane commits (`b7fdc75`, `152c4fb`, `2f17183`) adding `backend/fashx/pilot/ops_router.py`, `backend/fashx/pilot/ops_service.py`, `tests/phase_12/test_12_pilot_ops_endpoints.py`, route snapshot updates, and schema types. |
| `origin/feat/mvp-readiness` | `6a0d3f7` | Selectively ported onboarding fixes (`5da7ff6`, `6a0d3f7`) | `744edd6` (`chore(mobile): upgrade Expo to SDK 58...`) was intentionally NOT merged so mobile retains its verified Expo SDK 57 baseline (`expo-doctor` 21/21). |
| `origin/feat/slice3-closet-buy-fit` | `f0a5a6d` | Left unmerged (archival Oct 20, 2026 branch) | Early Slice 3 work (`b4bd83c`, `f0a5a6d`) predated RC governance and migrations `0030`–`0065`. |

---

## 2. Phase 13.1 P0 Engineering Fixes Implemented

All changes below live on `feat/phase13-mvp-reconciliation` and are cross-referenced in [integration-truth-matrix.md](integration-truth-matrix.md).

### 2.1 CI/CD, Container Build & AWS Terraform / ECS Alignment
- **Trivy Action Failure Root Cause (`.github/workflows/deploy-staging.yml:85`, `.github/workflows/deploy.yml:73`):** Upgraded `aquasecurity/trivy-action@v0.28.0` (which pinned deleted `aquasecurity/setup-trivy@v0.2.1`) to `aquasecurity/trivy-action@v0.36.0` (pins `aquasecurity/setup-trivy@3fb12ec12f41e471780db15c232d5dd185dcb514 # v0.2.6`).
- **Docker Build Context (`Dockerfile:6-11`):** Added `COPY packages ./packages` before `RUN pip wheel --no-cache-dir --wheel-dir /wheels .` so local workspace packages under `packages/` are available during wheel building.
- **Terraform Secrets, Git Tracking & Execution Role (`.gitignore`, `infra/aws/terraform/modules/ecs/main.tf`, `infra/aws/terraform/modules/secrets/`):** Fixed `.gitignore` (`secrets/` -> `/secrets/`) so `infra/aws/terraform/modules/secrets/` (`main.tf`, `outputs.tf`, `variables.tf`) is no longer ignored by Git when deploying root Terraform environments. Added `aws_iam_policy.ecs_execution_secrets_policy` granting `secretsmanager:GetSecretValue` and `secretsmanager:DescribeSecret` on `arn:aws:secretsmanager:*:*:secret:fashx/${var.environment}/*`, plus Secrets Manager resources for `fashx/${var.environment}/postgres/migration-url`, `auth/jwks-url`, `auth/issuer`, and `fashn/api-key`. Updated `infra/aws/scripts/validate_environment.sh` to check these secret paths.
- **ECS Task Definitions (10 JSON definitions + 5 templates):** Aligned `executionRoleArn` (`fashx-<env>-ecs-execution-role`) and `taskRoleArn` (`fashx-<env>-ecs-task-role`), fixed `"APP_ENV": "production"` across production task definitions, wired Supabase JWKS (`AUTH_MODE=jwks`, `AUTH_AUDIENCE=authenticated`, `AUTH_JWKS_URL`, `AUTH_ISSUER`), `STORAGE_BACKEND=s3`, `CORS_ORIGINS`, `PRIVACY_URL`, `TERMS_URL`, `ENABLE_B2B=false`, `TRYON_PROVIDER=fashn_api`, `FASHN_API_KEY`, and `FASHX_RETAILER_ALLOWED_HOSTS` in production. Updated `.env.staging.example` and added `test_ecs_task_definitions_validate_against_settings_and_terraform` in `tests/core/test_deployment_environments.py`.

### 2.2 VTO Dispatch, Request Response & Worker Consent Parity
- **`AcceptTryOnResult` Response Fix (`backend/fashx/tryon/application/accept_job.py`, `backend/fashx/tryon/router.py`):** Added missing `artifact_key: str = ""` field on `AcceptTryOnResult` so `POST /api/v1/tryon/jobs` no longer raises `AttributeError` when building responses.
- **Immediate Dispatch + Outbox Relay (`backend/fashx/tryon/router.py`, `backend/fashx/integration/outbox.py`):** Injected `get_tryon_dispatcher` on the try-on router for immediate Celery enqueue when accepted (marking the corresponding `OutboxMessageRecord` published), and wired `elif topic == "vto.job.queued":` inside `run_outbox_worker_once` via `CeleryTryOnJobDispatcher`.
- **Consent Parity (`backend/fashx/tryon/application/process_job.py`):** Added shared `_has_active_vto_consent(user_id)` helper checking `THIRD_PARTY_VTO_PROCESSING` with fallback to `body_photo` across worker execution checkpoints (pre-check, pre-inference, post-inference, and pre-upload). Covered in `tests/unit/tryon/lifecycle/test_vto_outbox_and_consent_parity.py`.

### 2.3 Automated Catalog Sync & Shopify Webhook Pipeline
- **Catalog Sync Orchestration (`backend/fashx/catalog/acquisition/automation_service.py`):** Implemented `enqueue_catalog_ingestion`, `enqueue_shopify_checkpoint_sync`, `enqueue_shopify_webhook_delivery`, `resolve_secret_value`, `execute_catalog_source_sync` (registered adapters, Shopify GraphQL, HTTPS `AuthorizedHttpFeedAdapter`, CSV `file_drop`), `execute_shopify_checkpoint_sync`, and `dispatch_due_scheduled_syncs` (`SyncScheduleService.get_due_schedules()` plus stalled queued-run recovery).
- **Shopify Mapper, Adapter & Webhook Processor (`backend/fashx/commerce/shopify/mapper.py`, `adapter.py`, `webhook_processor.py`):** Added `shopify_mapped_to_source_product`, `shopify_webhook_product_to_source_product`, `ShopifyCatalogAdapter.sync_into_pipeline`, and idempotent `process_webhook_delivery` / `process_pending_webhooks` handling `products/create`, `products/update`, `products/delete`, and `inventory_levels/update`.
- **Celery Tasks, Beat Schedules & Feed Query (`backend/fashx/workers/queue_config.py`, `backend/fashx/workers/app.py`, `backend/fashx/catalog/repositories/catalog_repository.py`):** Wired `ingest_catalog_feed`, `run_due_catalog_syncs`, `sync_shopify_checkpoint`, `process_shopify_webhook_event`, and `process_shopify_webhooks` alongside Beat schedules `catalog-scheduled-sync-5m` (300s) and `shopify-webhook-processor-15s` (15s); wired post-commit hooks in `manual_sync_service.py`, `merchant_commerce.py`, `webhook_service.py`, and `shopify_webhooks.py`; aligned `list_feed_candidates` on active statuses and `takedown_status == "NONE"`. Covered in `tests/unit/catalog/test_automated_catalog_sync_and_webhooks.py`.

### 2.4 API Contract Sync & Mobile Shopper Flow Fixes
- **Search `tryon_supported` Contract (`backend/fashx/catalog/search/`, `openapi.json`, `mobile/src/api/schema.d.ts`):** Added `tryon_supported: bool = False` on `ProductSearchResultItem` hydrated from `CanonicalGarment.tryon_supported`, regenerated `openapi.json` and `mobile/src/api/schema.d.ts` via `openapi-typescript@7.13.0`, and updated `mobile/app/(tabs)/explore.tsx` and search schemas to pass `item.tryon_supported ?? false`.
- **Onboarding & Auth Flows (`mobile/src/api/hooks.ts`, `mobile/app/_layout.tsx`, `mobile/app/onboarding/*`, `mobile/app/(auth)/*`):** Synchronized `useMe` / `syncMeState(qc)` with auth store and `AuthAndConfigGate` (ported `5da7ff6`), ported measurements/profile submission updates (`6a0d3f7`), fixed style quiz payload (`{ picks: [{ garment_id, liked: true }] }`) and forward navigation to `/onboarding/capture`, fixed signup email verification (`type: "signup"` OTP + resend) and password login toggle (`LoginScreen`) on `(auth)/sign-in.tsx`.
- **Try-On Capture Upload & PDP Consolidation (`mobile/src/lib/upload.ts`, `mobile/app/tryon/capture.tsx`, `mobile/app/products/[productId].tsx`):** Extracted shared `prepareAndUploadPhoto`, updated `capture.tsx` `handleConfirm()` to upload the captured shopper photo and pass the accepted `photoId` into `startTryOn.mutateAsync`, and redirected `/products/[productId]` to `/garment/${productId}` (`/(tabs)/explore` fallback). Covered in `mobile/__tests__/phase13_mvp_shopper_fixes.test.tsx`.

---

## 3. Observed Local Verification Results (Latest Runs)

Every command below executed directly in this workspace after all code changes; no failures occurred in runnable local scopes:

| Check | Exact Command / Scope | Observed Output |
|:---|:---|:---|
| Backend Ruff Lint | `.venv\Scripts\ruff.exe check .` | `All checks passed!` (exit 0) |
| Backend Mypy | `.venv\Scripts\mypy.exe .` | `Success: no issues found in 1895 source files` (exit 0) |
| OpenAPI Schema Sync | `npx -y openapi-typescript@7.13.0 openapi.json -o ...` vs `mobile\src\api\schema.d.ts` | `ExactEqual=True`, `NormalizedEqual=True` (exit 0) |
| Backend Non-Frozen Unit Suite | `python -m pytest tests -q -p no:cacheprovider -m "not frozen and not integration"` | `collected 3307 items / 620 deselected / 2687 selected`; `2678 passed, 9 skipped, 620 deselected, 10 warnings in 1414.23s (0:23:34)` |
| Backend Non-Frozen Integration Suite | `python -m pytest tests -q -p no:cacheprovider -m "integration and not frozen" -rs` | `collected 3307 items / 2946 deselected / 361 selected`; `341 passed, 19 skipped, 2946 deselected, 1 xfailed, 4 warnings in 261.97s (0:04:21)` |
| Mobile TypeScript Check | `Set-Location mobile; npx tsc --noEmit` | Exit 0 |
| Mobile ESLint Check | `Set-Location mobile; npx eslint . --max-warnings 0` | Exit 0 |
| Mobile Jest Suite | `Set-Location mobile; npx jest --ci --runInBand` | `Test Suites: 38 passed, 38 total`; `Tests: 249 passed, 249 total`; `Snapshots: 0 total`; `Time: 27.632 s` |
| Mobile Expo Diagnostics | `npx expo-doctor` (`mobile/`) | `Running 21 checks on your project... 21/21 checks passed. No issues detected!` (exit 0) |
| Docs Lint | `python scripts/docs_lint.py` | Verified at final documentation check (see final command output) |

### Explicit Accounting of Skipped Tests & Xfail in Local Pytest Runs
Verified with `-rs`:
- **Unit/E2E suite (`9 skipped`):** 2 provisioned dev/staging/prod DB URL checks (`tests/core/test_database_environment_isolation.py`), 2 destructive E2E checks (`E2E_ALLOW_DESTRUCTIVE != true`), 3 live VTO E2E/provider checks (`E2E_LIVE_VTO != true` or `ALLOW_LIVE_VTO_TESTS != true`), and 2 staging stress/outage drills (`FASHX_ENV=staging`).
- **Integration suite (`19 skipped, 1 xfailed`):** 4 live S3 checks (`tests/integration/storage/*` requiring live AWS S3 credentials + `FASHX_STORAGE_INTEGRATION=1`), 15 Postgres checks (`TEST_DATABASE_URL not set` across `tests/integration/test_erasure.py` [8] and `tests/integration/test_single_photo_deletion.py` [7]), and 1 expected xfail in `tests/integration/test_erasure.py`.

---

## 4. Remaining Unverified Gates & Environment Limits (`AGENTS.md` Rule 14)

The following items **could not** be verified in the local Windows environment and remain open blockers before staging sign-off or production launch:
1. **PostgreSQL & Alembic Verification (`-m db`, `alembic`, `local_gate.sh`):** No Docker daemon or PostgreSQL server is installed locally. `alembic upgrade head; downgrade -1; upgrade head; alembic check`, `pytest -m db`, and `scripts/ci/local_gate.sh` must run in CI Postgres 16 / Linux before merge.
2. **Docker Image & Live AWS Cloud Deployment:** No local Docker engine; `Dockerfile` build, GitHub Actions OIDC deploy, Terraform provisioning of `fashx/<env>/*` secrets, ECS service health (`api`, `tryon`, `ingest`, `beat`, `migration`), ElastiCache Redis connectivity, and live S3 presigned operations remain unverified.
3. **External Supabase Auth Tenant:** Live Supabase project creation, JWKS endpoint URL, issuer secret provisioning, and real E2E signup/OTP/password token validation remain unverified.
4. **Live VTO Commercial Inference (`TRYON_PROVIDER=fashn_api`):** Valid FASHN API key provisioning, live inference execution, latency/cost measurement, and human realism evaluation (`G3 >= 3.5`) remain unverified.
5. **Live Merchant Pilot & Shopify Connectivity:** Signed partner authorization, live Shopify OAuth/GraphQL catalog pulls, live Shopify HMAC webhook deliveries, and `merchant-portal/` frontend builds (`merchant-portal/node_modules` not installed locally; `ENABLE_B2B=false` in MVP production config) remain unverified.
6. **Physical Device E2E Walkthrough:** Physical iOS/Android test execution covering camera permissions, photo capture/upload, auth flows, explore/PDP navigation, live try-on, and closet flows remains pending.
