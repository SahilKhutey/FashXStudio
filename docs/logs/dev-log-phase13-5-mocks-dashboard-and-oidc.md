# Development Log — Phase 13.5 Stub Removal, Merchant Metrics, OIDC Flow & Fail-Closed Guards

- **Date**: 2026-12-17
- **Branch**: `feat/phase13-mvp-reconciliation`

## Bugs Fixed & Stubs Replaced With Real Logic
- **Merchant Dashboard `AttributeError` & Hardcoded Zeros (`backend/fashx/merchant_dashboard/reporting_service.py`, `router.py`)**:
  - Replaced hardcoded zero response on `GET /api/v1/merchant/dashboard/images` and `None` fields on `get_overview()` with real `CatalogImageAsset` status aggregation (`get_image_summary`).
  - Caught and fixed a real runtime `AttributeError` (`MerchantProduct.is_active` does not exist; replaced with `func.lower(MerchantProduct.status) == "active"`).
  - Replaced nonexistent `IngestRun.*_count` attribute lookups with real `IngestRun.counts` dictionary decoding.
- **Catalog Stub Adapters (`backend/fashx/catalog/adapters/{affiliate_api,feed,merchant_api,partner_export}.py`)**: Converted silent `return []` stubs into fail-closed `NotImplementedError` errors naming the implemented adapters.
- **Production Demo-Router Guard (`backend/fashx/main.py`)**: Excluded `visual_router` (static mock demo templates) when `settings.is_production` is true while preserving dev/test routes snapshot compatibility.
- **Mobile Buy-Click, Saved Looks & Runtime Env Guards (`mobile/app/garment/[id].tsx`, `mobile/app/wardrobe/looks/create.tsx`, `mobile/src/features/wardrobe/components/CreateLookForm.tsx`, `mobile/src/lib/env.ts`)**: Added dismissible PDP buy-click error feedback, prevented unhandled rejections and dead 404 calls to unimplemented `/wardrobe/looks`, and blocked missing/dummy Supabase config in production.
- **Merchant Portal OIDC Flow (`merchant-portal/src/`)**: Added `/callback` (`signinRedirectCallback()`), `AuthProvider` with `configureApiAuth` bearer token provider, `RequireAuth` guard on `/overview`, `Sign out`, missing-config/login error UI, real `image_assets_processed`/`image_assets_failed` KPI cards, and `vite-env.d.ts`.
- **Follow-up Polish (`export_service.py`, `merchant_dashboard/router.py`, `mobile/app/settings/index.tsx`)**: Added `image_assets_processed`/`image_assets_failed` rows to `build_overview_csv()` (verified in `test_export_and_support.py`), replaced nullable `source_type` fallback in `get_dashboard_integrations` with `s.source_type or s.kind`, and replaced raw `EXPO_PUBLIC_API_URL` fallback in `SettingsScreen` diagnostics with `env.apiUrl`.

## Observed Local Verification Results
- Mobile `npx tsc --noEmit` & `npx eslint . --max-warnings 0`: exited `0`.
- Mobile `npx jest --ci --runInBand`: `Test Suites: 42 passed, 42 total`, `Tests: 268 passed, 268 total` (`Time: 26.459 s`).
- Mobile `npx expo export --platform android`: `Android Bundled 20330ms node_modules\expo-router\entry.js (1676 modules)`.
- Mobile `npx expo-doctor`: `21/21 checks passed. No issues detected!`.
- Backend `ruff check .`: `All checks passed!`.
- Backend `mypy .`: `Success: no issues found in 1897 source files`.
- Backend `bandit -r backend/fashx -ll -ii -q`: exited `0` (prior to follow-up 2-line CSV/source_type edits).
- Backend pytest (`tests/merchant_dashboard tests/security/test_routes_snapshot.py tests/security/test_b2b_flag.py`): `19 passed, 6 warnings in 31.89s`. Prior full sweep before `reporting_service.py` follow-up fix: `2 failed, 691 passed, 1 skipped` (caught the real `MerchantProduct.is_active` bug and missing test fixture fields).

## Unverified Locally (Require External Dependencies / Cloud / Hardware)
- `merchant-portal/`: `node_modules` is absent locally; `tsc`, `vitest`, and `vite build` were not run (no packages installed without approval).
- PostgreSQL 16 / Redis 7 / Docker absent locally: `alembic upgrade head; downgrade -1; upgrade head; alembic check`, `-m db` tests, and `scripts/ci/local_gate.sh` remain unverified.
- External live services remain unprovisioned/mocked in `.env` and `mobile/.env`: Supabase project (`dummy-fashx.supabase.co` in local `mobile/.env`), `TRYON_PROVIDER=fashn_api`, AWS ECS/RDS/ElastiCache/S3 staging deployment, authorized merchant catalog feed, and physical Android/iOS devices.
