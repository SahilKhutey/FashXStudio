# Dev Log — Phase 13.6: Explore Faceted Filters, Closet Filters & Self-Serve Merchant Portal

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Engineering Decisions & Fixes
1. **Test Failure Diagnosed & Fixed (`mobile/__tests__/phase13_6_explore_filters_and_closet.test.tsx`):**
   - Initial full-suite run (`task-2164`) failed with 2 failures (`1 failed, 42 passed, 43 total`; `2 failed, 268 passed, 270 total`): Test 1 (`opens Explore filter modal...`) exceeded Jest's 5,000 ms default timeout, leaving overlapping `act()` calls that corrupted Test 2 (`filters Closet items...`).
   - Running the file alone with `--testTimeout=15000` passed (`8063 ms` for Test 1, `202 ms` for Test 2), confirming the issue was test execution speed rather than broken component logic.
   - Replaced recursive `findAll` + `collectText` chip lookups with `findAllByProps({ accessibilityLabel: "Filter by ..." })` matching `CategoryChip`. Full suite (`task-2214`) then passed `43/43` suites (`270/270` tests) in `20.488 s` with no open-handles warning.
2. **Merchant Portal Safety & Error-State Hardening (static review against backend routers/schemas):**
   - Verified `merchant_dashboard/router.py`, `merchant_dashboard/schemas.py`, `api/v1/merchant_commerce.py`, and `merchant-portal/src/api/client.ts` (including HTTP `204` handling for `DELETE /shopify/connection`).
   - Added `isSafeDownloadUrl` protocol validation (`https:`, `http:`, or non-protocol-relative `/`) and `startDate <= endDate` validation in `ExportsPage.tsx`.
   - Disabled `Trigger Shopify Sync` unless a Shopify connection has `status === "ACTIVE"` (matching backend `409 SHOPIFY_CONNECTION_NOT_ACTIVE`) and disabled `Disconnect` when already `DISCONNECTED`, with explicit helper copy in `IntegrationsPage.tsx`.
   - Guarded empty-state text behind `!isLoading && !isError` and added visible error alerts in `IntegrationsPage.tsx`, `SupportPage.tsx`, and `CatalogPage.tsx` so failed API calls never render as empty datasets.
3. **Observed UX Note (not yet changed):**
   - `ExploreScreen` returns an early skeleton on `isLoading`, which replaces the filter header whenever a new query key (filter combination) loads for the first time. Deferred `keepPreviousData` change to avoid altering existing search behavior without dedicated tests.

## Files Changed in Phase 13.6
- Modified: `mobile/app/(tabs)/explore.tsx`, `mobile/app/(tabs)/closet.tsx`, `merchant-portal/src/App.tsx`, `merchant-portal/src/main.tsx`, `merchant-portal/src/features/overview/DashboardPage.tsx`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `mobile/__tests__/phase13_6_explore_filters_and_closet.test.tsx`, `merchant-portal/src/styles.css`, `merchant-portal/src/components/PortalLayout.tsx`, `merchant-portal/src/features/{catalog,integrations,exports,support}/*`, Phase 13.6 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `backend/`, `database/`.
