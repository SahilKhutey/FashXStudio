# Dev Log — Phase 13.22: Export Formula/Orphan Hardening, Support Pagination Bounds, Expired Status Flush & Deep Widget Event Sanitization

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **CSV Whitespace/Newline Formulas, Orphaned Export CSVs & Unpersisted `EXPIRED` Status (`export_service.py`, `router.py`):**
   - `safe_csv_cell` missed leading `\n` and whitespace-prefixed formulas; `create_export` could leave orphaned CSV objects if `flush()` failed; `get_download_url` raised `410` without flushing/committing `EXPIRED`. Fixed all three.
2. **Unbounded Support Ticket Listing (`support_service.py`, `router.py`):**
   - Added `limit` (`1..200`, default `50`) query param and service clamp.
3. **Unflushed Expired Widget Session (`session_service.py`):**
   - Flushed `WidgetSessionStatus.EXPIRED` before raising `401`.
4. **Shallow Analytics Context Redaction (`analytics_service.py`):**
   - Added `authorization`, `password`, `secret`, and `cookie` to `_FORBIDDEN_EVENT_KEYS` and made `sanitize_event_context` recurse into nested dicts/lists (fixing scalar-leaf truncation caught by unit test).

## Files Changed in Phase 13.22
- Modified: `backend/fashx/merchant_dashboard/export_service.py`, `backend/fashx/merchant_dashboard/support_service.py`, `backend/fashx/merchant_dashboard/router.py`, `backend/fashx/b2b/widget_core/session_service.py`, `backend/fashx/b2b/widget_core/analytics_service.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_22_export_support_and_widget_hygiene.py`, Phase 13.22 task/dev logs.
- Untouched: `mobile/`, `static/widget/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
