# Task Log — Phase 13.3 PDP Size Chart, Try-On Cancel, Explore Error UX & Staging CI Guard

- **Branch**: `feat/phase13-mvp-reconciliation`
- **Status**: `IMPLEMENTED & TESTED LOCALLY — POSTGRES, CLOUD DEPLOY & LIVE PILOT VERIFICATION PENDING`

## Completed Tasks
1. Added `queryKeys.productSizeChart(productId, unit)` in `mobile/src/app-shell/queryKeys.ts`, created `useProductSizeChart` with `keepPreviousData` in `mobile/src/features/product-size/hooks.ts` (exported via `mobile/src/features/product-size/index.ts`), and wired `<ProductSizeChart>` with CM/IN unit switching and fail-closed unavailable handling onto `mobile/app/garment/[id].tsx`.
2. Wired `useCancelTryOn()` into active in-progress renders on `mobile/app/tryon/[jobId].tsx` (`Cancel try-on` action, inline cancel error banner, and distinct `Try-on cancelled` terminal heading).
3. Wrapped `handleSave` errors on `mobile/app/(tabs)/explore.tsx` into a dismissible inline error banner and wired `ProductCard.onTryOn` for `tryon_supported` search items.
4. Guarded the remote Python/staging diagnostic steps (`setup-python`, `pip install`, `validate_*.py`, `generate_report.py`) in `.github/workflows/staging-validation.yml` behind `steps.check-role.outputs.configured == 'true'` with an explicit skip notice when AWS staging roles are unconfigured.
5. Added Jest verification coverage in `mobile/__tests__/phase13_3_pdp_sizechart_and_tryon_cancel.test.tsx`.
