# Task Log — Phase 13.5 Stub Removal, Merchant Metrics, OIDC Flow & Fail-Closed Guards

- **Branch**: `feat/phase13-mvp-reconciliation`
- **Status**: `IMPLEMENTED & TESTED LOCALLY — MERCHANT PORTAL DEPS, POSTGRES, CLOUD DEPLOY & LIVE PILOT VERIFICATION PENDING`

## Completed Tasks
1. Added `buyError` state, `onError` callback, and dismissible inline error banner for `executeBuy` on `mobile/app/garment/[id].tsx`, removing silent checkout-handoff failures.
2. Wrapped `CreateLookForm.submit()` (`mobile/src/features/wardrobe/components/CreateLookForm.tsx`) in `try/catch` to avoid unhandled promise rejections and gated `mobile/app/wardrobe/looks/create.tsx` behind an honest unavailable view until backend `/wardrobe/looks` routes and Postgres migrations exist.
3. Hardened `validateRuntimeConfig` in `mobile/src/lib/env.ts` so production builds fail closed on missing or dummy Supabase URLs/keys (`dummy-fashx.supabase.co`, `dummy-anon-key`), and extended `mobile/__tests__/runtime_config.test.ts`.
4. Implemented `MerchantReportingService.get_image_summary(merchant_id)` over `CatalogImageAsset` in `backend/fashx/merchant_dashboard/reporting_service.py`, wired it into both `GET /api/v1/merchant/dashboard/images` (`router.py`) and `get_overview()`, fixed `MerchantProduct.is_active` → `func.lower(MerchantProduct.status) == "active"` (fixing an `AttributeError` 500 on catalog/overview endpoints), and decoded real `IngestRun.counts` dictionary keys (`fetched`/`inserted`/`updated`/`rejected`/`quarantined`).
5. Replaced silent `return []` stubs in `backend/fashx/catalog/adapters/{affiliate_api,feed,merchant_api,partner_export}.py` with explicit `NotImplementedError` pointing to real adapters (`AuthorizedHttpFeedAdapter`, `ShopifyAdapter`, `PartnerFeedAdapter`).
6. Gated `visual_router` off in production (`if not settings.is_production:`) in `backend/fashx/main.py` while keeping dev/test snapshots intact.
7. Implemented lazy singleton `UserManager` (`oidc.ts`), `AuthProvider` (`authContext.tsx`) with `configureApiAuth` token wiring and session expiry events, `/callback` (`CallbackPage.tsx`), `RequireAuth` route protection on `/overview` (`App.tsx`), login error UI (`LoginPage.tsx`), Sign Out + real image KPI cards (`DashboardPage.tsx`), and `src/vite-env.d.ts` under `merchant-portal/`.
8. Added `mobile/__tests__/phase13_5_pdp_buy_looks_and_env.test.tsx` and `tests/merchant_dashboard/test_image_summary_and_prod_guards.py`.
9. Included `image_assets_processed` and `image_assets_failed` in `build_overview_csv()` (`backend/fashx/merchant_dashboard/export_service.py`), updated `get_dashboard_integrations` (`router.py`) to report `s.source_type or s.kind` instead of `"None"`, and pointed `SettingsScreen` diagnostics (`mobile/app/settings/index.tsx`) to `env.apiUrl`.
