# Task Log — Phase 13.20: Embeddable Storefront Widget v2 Hardening & Legacy v1 Safety Cleanup

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Base commit:** `fc8a568` (Phase 13.5 pushed; Phases 13.6–13.20 uncommitted locally)
- **Status:** Local JS syntax/VM checks and Python verification complete; real browser/Shopify storefront embed and Postgres/cloud/live integrations unverified locally.

## Scope Completed
1. **Storefront Widget v2 Hardening (`static/widget/v2/fashx-widget.js`, `18318` bytes < 45KB budget):**
   - Added `isSafeUrl()` enforcing `https://` (or `http://localhost` / `http://127.0.0.1` for local dev) with no embedded credentials on `API_BASE`, `reservation.upload_url`, and `data.result.image_url` (unsafe `data-fashx-api` falls back to `https://api.fashxstudio.com`).
   - Added `createIdempotencyKey()` using `crypto.randomUUID()` with CSPRNG `crypto.getRandomValues` UUIDv4 fallback for older mobile WebViews.
   - Added `clearError()` and reset `photo`, `uploadId`, `idempotencyKey`, preview element, and submit button whenever an invalid file type or `>10 MB` file is selected.
   - Disabled `[data-consent-continue]` during consent submission to prevent duplicate POSTs; re-initialized session if `"Try it on"` is clicked without a valid `sessionToken`.
   - Added upload deduplication (`if (!this.uploadId)`) so retries after transient `POST /widget/v1/tryon` errors do not re-upload the same photo.
   - Added `[data-restart]` `"Start new session"` button for `SESSION_EXPIRED` (`401`) or init failure recovery; returned quietly from `pollJob()` when `this.destroyed === true` instead of throwing a bogus timeout error.
2. **Legacy Widget v1 Safety Cleanup (`static/widget/fashx-widget.js`, `15878` bytes):**
   - Added `escapeHtml()` for `buttonText` and `safeCssColor()` for `buttonColor`/`textColor` before `shadowRoot.innerHTML` interpolation.
   - Removed fake fallbacks (`'sess_demo_fallback'`, `'data:image/jpeg;base64,samplephoto'`, and `data.result_image_url || previewImg.src`), sent `Authorization: Bearer`, and checked `if (!res.ok)` and `if (!data.result_image_url)`.
3. **Verification Tests:**
   - Added `tests/unit/test_phase13_20_widget_security_and_size.py` (2 tests).
   - Ran a Node VM behavioral check exercising unsafe `data-fashx-api` fallback, invalid-file state clearing, non-HTTPS upload URL rejection, and quiet `destroy()` during `pollJob()`.

## Exact Verification Outputs
- **Full backend Bandit medium/high scan** (`.venv\Scripts\python.exe -m bandit -q -ll -r backend/fashx`, exit `1`, `91084` LOC scanned):
  - `High: 0`, `Medium: 3` (all 3 pre-existing `B608` Low-confidence hardcoded allowlist SQL strings in `backend/fashx/application/erasure.py` lines 226/313/324), `#nosec: 0`.
- **Widget syntax & size** (`node --check static/widget/v2/fashx-widget.js`, `node --check static/widget/fashx-widget.js`, exit `0`):
  - `static/widget/v2/fashx-widget.js`: `18318` bytes (`< 45KB`)
  - `static/widget/fashx-widget.js`: `15878` bytes
- **Node VM behavioral check** (exit `0`):
  - `WIDGET_V2_VM_CHECKS_OK`
- **Ruff & Python pytest** (`BypassSandbox: true`, exit `0`):
  - `.venv\Scripts\ruff.exe check tests/unit/test_phase13_20_widget_security_and_size.py`: `All checks passed!`
  - `python -m pytest -m "not db and not frozen" tests/unit/test_phase13_20_widget_security_and_size.py tests/phase_10/test_10_6_merchant_platform_e2e.py tests/security/test_routes_snapshot.py`: `6 passed, 2 warnings in 12.41s`

## Unverified Locally (External / Environment Blockers)
- Live browser/Shopify storefront embed test of `fashx-widget.js` against a deployed backend & S3 presigned URL.
- `mobile/` (unchanged in 13.20; latest verified suite remains Phase 13.17: `49 passed, 49 total`, `287 passed, 287 total`).
- `merchant-portal/`: `node_modules` and `package-lock.json` are absent locally (`npm install` not run without approval); `tsc`, `vitest`, `eslint`, and `vite build` were NOT executed.
- PostgreSQL 16 / Redis 7 / Docker (`-m db`, `alembic upgrade/downgrade/check`, `scripts/ci/local_gate.sh`): unavailable on this Windows host.
- GitHub Actions PR CI, AWS ECS/RDS/ElastiCache/S3 staging deployment, live Supabase Auth/JWKS, funded `FASHN_API_KEY`, signed live merchant catalog feed, and physical Android/iOS device testing.
