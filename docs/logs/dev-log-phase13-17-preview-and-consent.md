# Dev Log — Phase 13.17: PhotoPreview Error Display, Consent Screen Error/Config Recovery & EXIF Normalization Logging

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Silent Upload/Try-On Failure in Preview Mode (`mobile/src/features/tryon/components/PhotoPreview.tsx`, `mobile/app/tryon/capture.tsx`, `mobile/src/features/tryon/errors.ts`):**
   - `handleConfirm()` set `error` when upload or `startTryOn` failed, but `mode` stayed `"preview"` and `PhotoPreview` did not accept or render `error`. Added an `error` prop + alert box to `PhotoPreview`, cleared `error` on retake, preserved `UploadError.message` fallback, and added upload/rate-limit/quota messages to `mapTryOnErrorCode`.
2. **Broken Error Key (`errors.[object Object]`) & Stuck Config State (`mobile/app/onboarding/consent.tsx`):**
   - `consent.tsx` called `t(errorKey(grant.error))` with an `Error` object instead of a string error code (and `en.json` defines no `errors.*` map). Switched to extracting `code` and calling `getErrorMessage(errCode)`, surfaced `/config` failures with `"Try again"`, replaced `cfg!.consent_version` with an explicit guard, and caught `WebBrowser.openBrowserAsync` rejections.
3. **Final Silent Catch in Core Backend Subsystems (`backend/fashx/tryon/validation/image_inspector.py`):**
   - Replaced `except Exception: pass` around `ImageOps.exif_transpose` with `logger.warning(...)`. Re-running Bandit `B110` across `tryon`, `workers`, `commerce`, `account`, and `fit` exited `0`.

## Files Changed in Phase 13.17
- Modified: `mobile/src/features/tryon/components/PhotoPreview.tsx`, `mobile/app/tryon/capture.tsx`, `mobile/src/features/tryon/errors.ts`, `mobile/app/onboarding/consent.tsx`, `backend/fashx/tryon/validation/image_inspector.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `mobile/__tests__/phase13_17_preview_and_consent.test.tsx`, `tests/unit/test_phase13_17_image_inspector_exif.py`, Phase 13.17 task/dev logs.
- Untouched: `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
