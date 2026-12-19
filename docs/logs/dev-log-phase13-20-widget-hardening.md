# Dev Log — Phase 13.20: Embeddable Storefront Widget v2 Hardening & Legacy v1 Safety Cleanup

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Widget v2 Security, Error Hygiene & Recovery Gaps (`static/widget/v2/fashx-widget.js`):**
   - `API_BASE`, `upload_url`, and `result.image_url` were not validated for `https://` / no-credentials.
   - `crypto.randomUUID()` lacked a fallback for older WebViews.
   - Selecting an invalid file after a valid one kept the previous photo enabled and left `[data-submit]` clickable; stale errors persisted across valid actions.
   - Consent submit allowed double-clicking; retrying a failed `POST /widget/v1/tryon` re-uploaded the same photo unnecessarily.
   - `SESSION_EXPIRED` (`401`) and failed initialization had no `"Start new session"` button, and `destroy()` mid-poll fell through to throw a bogus timeout error.
2. **Legacy Widget v1 XSS & Fake Fallback Data (`static/widget/fashx-widget.js`):**
   - Raw `buttonColor`, `textColor`, and `buttonText` were interpolated into `shadowRoot.innerHTML`; `tryon` fell back to `'sess_demo_fallback'`, `'data:image/jpeg;base64,samplephoto'`, and `previewImg.src` without checking `res.ok`. Escaped HTML/CSS inputs, switched to `Authorization: Bearer`, enforced `res.ok` + non-empty `result_image_url`, and removed all fake fallbacks.

## Files Changed in Phase 13.20
- Modified: `static/widget/v2/fashx-widget.js`, `static/widget/fashx-widget.js`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_20_widget_security_and_size.py`, Phase 13.20 task/dev logs.
- Untouched: `backend/`, `mobile/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
