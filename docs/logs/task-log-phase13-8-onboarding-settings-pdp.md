# Task Log — Phase 13.8: Onboarding Size Persistence, Settings Error Truth & PDP Recovery

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.8 uncommitted locally)
- **Status:** Local mobile checks complete; `merchant-portal/` build/tests and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Onboarding Size Persistence (`mobile/app/onboarding/profile.tsx`):**
   - Persisted Step 0 `topSize` and `bottomSize` to `PUT /profile/me/category-sizes` (`TOPS` and `BOTTOMS`, `size_system: "IN"`) during Step 2 submission so onboarding selections are no longer discarded.
2. **Onboarding Style Quiz Recovery (`mobile/app/onboarding/quiz.tsx`):**
   - Added visible inline error text (`accessibilityRole="alert"`) when `save.isError` (`POST /onboarding/style-quiz/picks` fails).
   - Added a `Retry` button on the empty-catalog screen for all users (previously only `isDevTokenEnabled()` users had a skip button).
3. **Onboarding Capture Cold-Boot Safety (`mobile/app/onboarding/capture.tsx`):**
   - Added `useAuthStore.getState().me?.user_id` fallback when `me?.user_id` has not hydrated yet (matching `consent.tsx` and `tryon/capture.tsx`).
4. **Settings Error Truth & Typed Notices (`mobile/app/settings/index.tsx`):**
   - Converted `actionNotice` to `{ kind: "ok" | "err"; text: string } | null` with error styling (`#FEF2F2`/`#FECACA`/`#B91C1C`) and a `Dismiss` button.
   - Surfaced `isProfileError` (with `Retry`) on Reference Portrait and DPDP Consent cards instead of falsely displaying `"No active portrait reference on file"` or `"NOT GRANTED"` badges when `/profile/{userId}/derived` fails.
   - Surfaced `isFitProfileError` (with `Retry Fit Profile`) instead of falsely displaying `INCOMPLETE` when `/profile/fit` fails.
5. **PDP Error Recovery (`mobile/app/garment/[id].tsx`):**
   - Added a `Back to Explore` button on the `isError || !garment` view (using `router.canGoBack()` with fallback to `/(tabs)/explore`).
   - Added a `Review Privacy & Consent` recovery button when `tryOnError` matches `/consent/i` (routing to `/onboarding/consent`).
   - Added `Dismiss` buttons on `saveError` and `tryOnError` boxes.
6. **Regression Test (`mobile/__tests__/phase13_8_onboarding_settings_pdp.test.tsx`):**
   - Covers Settings error-truth badges + retry, PDP `Back to Explore` fallback + consent recovery + dismiss, StyleQuiz empty-catalog retry + save error, and Onboarding Profile `PUT /profile/me/category-sizes` persistence.

## Exact Verification Outputs
- **Mobile typecheck, lint & full Jest** (`cd mobile; npx tsc --noEmit; npx eslint . --max-warnings 0; npx jest --ci --runInBand`, exit `0`, Duration: `32s`):
  - `Test Suites: 45 passed, 45 total`
  - `Tests:       278 passed, 278 total`
  - `Time:        20.353 s, estimated 25 s`
- **Mobile Android bundle** (`npx expo export --platform android`, exit `0`, Duration: `26s`):
  - `Android Bundled 13473ms node_modules\expo-router\entry.js (1676 modules)`
  - `_expo/static/js/android/entry-aa480f891e331aa81fe571242517aa20.hbc (4.9MB)`
- `backend/` and `database/` were not modified in Phase 13.8.

## Unverified Locally (External / Environment Blockers)
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally; `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
