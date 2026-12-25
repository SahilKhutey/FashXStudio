# Dev Log — Phase 13.8: Onboarding Size Persistence, Settings Error Truth & PDP Recovery

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs & Fixes
1. **Discarded Onboarding Sizes (`mobile/app/onboarding/profile.tsx`):**
   - Step 0 collected and validated `topSize` and `bottomSize` (`XS`–`XXL`), then discarded them on submit. Verified `backend/fashx/profile/router.py:443` exposes `PUT /api/v1/profile/me/category-sizes` with `SizeSystem.IN` and `ProductCategory.{TOPS,BOTTOMS}`, and wired Step 2 submit to persist both.
2. **Duplicate Block Caught During Edit (`mobile/app/settings/index.tsx`):**
   - Initial `edit_file` matched all 4 occurrences of `<View style={[styles.consentItem, { borderBottomColor: colors.border }]}>`; removed the 3 duplicate `isProfileError` wrappers before testing.
3. **Initial Test Failure (`task-2457`):**
   - Failed `1 failed, 44 passed, 45 total` (`2 failed, 276 passed, 278 total`) due to two test-fixture mismatches: `useDerivedProfile` requires `hasSession: true` in `useAuthStore`, and `useGarmentDetail` requests `/garments/${id}` (not `/catalog/garments/${id}`). Fixed both; re-run (`task-2469`) passed `45/45` suites (`278/278` tests) in `20.353 s`.
4. **Legacy Helper Modules Left Intact:**
   - Verified `mobile/src/features/product-detail/api.ts`, `onboarding.service.ts`, and `wardrobe/api.ts` are still imported by existing Phase 9 tests (`phase09_3_onboarding.test.tsx`, `phase09_9_exit_gate.test.tsx`, `closet_and_offers.test.tsx`); left untouched to avoid breaking those tests.

## Files Changed in Phase 13.8
- Modified: `mobile/app/onboarding/profile.tsx`, `mobile/app/onboarding/quiz.tsx`, `mobile/app/onboarding/capture.tsx`, `mobile/app/settings/index.tsx`, `mobile/app/garment/[id].tsx`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `mobile/__tests__/phase13_8_onboarding_settings_pdp.test.tsx`, Phase 13.8 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `backend/`, `database/`.
