# Task Log — Phase 13.6: Explore Faceted Filters, Closet Filters & Self-Serve Merchant Portal

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5)
- **Status:** Local mobile checks complete; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Mobile Explore Faceted Filter Modal (`mobile/app/(tabs)/explore.tsx`):**
   - Wired `useSearchFacets` to load live `brands` (`name (count)`) and `price_range` hints (`Available: ₹min – ₹max`) from `/api/v1/search/facets`.
   - Added bottom-sheet filter `Modal` with `In Stock Only`, `SIZE_OPTIONS` (`XS`–`XXL`), `Min ₹` / `Max ₹` inputs validated via `validatePriceRange`, `Apply Filters`, and `Clear All`.
   - Added active filter count badge (`Filters (N)`) and horizontal `Clear` chip.
2. **Mobile Closet Filters & Try-On Shortcut (`mobile/app/(tabs)/closet.tsx`):**
   - Added `CLOSET_FILTERS` (`All Saved`, `Try-On Looks`, `Garments`) backed by `Boolean(item.tryon_artifact_id)`.
   - Added `View & Try On` shortcut button routing to `/garment/${item.garment_id}`.
   - Updated section header count (`X of Y saved`) and empty-state reset action (`Show all saved`).
3. **Self-Serve Merchant Portal (`merchant-portal/src/` — zero new dependencies):**
   - Added `src/styles.css` (imported by `src/main.tsx`) and `src/components/PortalLayout.tsx` with sidebar navigation and Sign out.
   - Wired 5 protected routes in `src/App.tsx`: `/overview`, `/catalog`, `/integrations`, `/exports`, `/support` (removed duplicate Sign out button in `DashboardPage.tsx`).
   - Added `src/features/catalog/{api.ts,CatalogPage.tsx}` (`/merchant/dashboard/{catalog,images,ingestion}`).
   - Added `src/features/integrations/{api.ts,IntegrationsPage.tsx}` (`/merchant/dashboard/integrations`, `/merchant/commerce/connections`, `/merchant/commerce/shopify/{connect,sync,connection}`), with error states (avoiding empty-state masking), `ACTIVE` gating for sync trigger, and disconnect confirmation.
   - Added `src/features/exports/{api.ts,ExportsPage.tsx}` (`POST /exports`, `GET /exports/{id}`, `GET /exports/{id}/download`), with `startDate <= endDate` validation and `isSafeDownloadUrl` protocol check (`https:`, `http:`, or non-protocol-relative `/`).
   - Added `src/features/support/{api.ts,SupportPage.tsx}` (`GET/POST /merchant/dashboard/support`) with error states.
4. **Regression Test & Selector Optimization (`mobile/__tests__/phase13_6_explore_filters_and_closet.test.tsx`):**
   - Added tests covering Explore filter modal open, price-range hint, invalid price range error, applying brand/size/price facets, `Filters (3)` badge, `Clear` reset, and Closet `Try-On Looks`/`Garments` filtering plus `Try on Embroidered Saree` navigation.
   - Switched chip lookups from O(N^2) `findAll` + `collectText` to O(N) `findAllByProps({ accessibilityLabel: "Filter by ..." })` after the initial full-suite run timed out at 5,000 ms (and dropped Test 1 from 8,063 ms to pass cleanly in the full 43-suite run).

## Exact Verification Outputs
- `cd mobile; npx tsc --noEmit; npx eslint . --max-warnings 0; npx jest --ci --runInBand` (exit `0`, Duration: `32s`):
  - `Test Suites: 43 passed, 43 total`
  - `Tests:       270 passed, 270 total`
  - `Time:        20.488 s, estimated 25 s`
- `cd mobile; npx expo export --platform android ...` (exit `0`, Duration: `39s`):
  - `Android Bundled 30301ms node_modules\expo-router\entry.js (1676 modules)`
  - `_expo/static/js/android/entry-dc663984307b1da2f5e0a1908db78b8b.hbc (4.9MB)`
- OpenAPI cross-check (`audit_api_paths.py`, exit `0`):
  - `Total api()/request() call literals found: 83`
  - `Unmatched API call literals: 10` (0 unmatched from `merchant-portal/src/`; 4 template-query expressions `/feed${cursorParam}`, `/products/${encodeURIComponent(productId)}/size-chart${queryStr}`, `/profile/fit/measurements/history${query}`, `/search/facets${qs ?`; 6 literals in legacy helpers `product-detail/api.ts`, `onboarding.service.ts`, `wardrobe/api.ts`).
- `backend/` files were not modified in Phase 13.6.

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without user approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed merchant catalog feed, and physical Android/iOS device testing.
