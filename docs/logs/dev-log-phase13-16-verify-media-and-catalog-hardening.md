# Dev Log — Phase 13.16: Auth Verify Recovery, Media Cleanup/Telemetry & Catalog SSRF/Schedule Hardening

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Empty Email Calls & Trapped User (`mobile/app/(auth)/verify.tsx`):**
   - If route params lacked `email` (e.g. deep link or reload), `VerifyScreen` rendered a blank email subtitle, ran the resend timer, and still allowed calling `supabase.auth.verifyOtp` / `resend` with `email: ""`. Added normalized `hasEmail` guard, dedicated missing-email recovery screen, and a `"Back to Sign In"` link in both states.
2. **Orphaned Final Media & False Deletion Metric (`backend/fashx/media/service.py`):**
   - A DB error after `storage.put(upload.final_key, ...)` left an unreferenced photo in storage; `delete_media` swallowed storage errors silently and still emitted `MediaDeletionCompleted`; quarantine cleanup swallowed exceptions silently. Added orphan cleanup, `logger.warning(..., exc_info=True)` on all three paths, and gated `MediaDeletionCompleted` vs `MediaDeletionDeferred` on actual deletion success (keeping `status="DELETION_PENDING"` contract intact).
3. **IPv4-Mapped IPv6 SSRF Bypass & Redirect Handling (`backend/fashx/catalog/acquisition/http_client.py`):**
   - `IPv6Address("::ffff:127.0.0.1") in IPv4Network("127.0.0.0/8")` evaluates to `False` in Python. Unwrapped `ip_addr.ipv4_mapped` before network checks, resolved relative redirect URLs via `urljoin`, and rejected redirect chains beyond one hop.
4. **Unencoded Cursor & Misleading Health Message (`backend/fashx/catalog/acquisition/adapters/authorized_http_feed.py`):**
   - Pagination cursors containing `&`, `+`, or `=` were interpolated raw into query strings, and `health_check()` reported `"Remote feed accessible"` even for non-200/304 responses. Added `quote(cursor, safe="")` and accurate HTTP status messaging.
5. **Catalog Sync Resource Leak, `file_drop` Checks & Uncleared Schedule Runs (`automation_service.py`, `sync_schedule_service.py`):**
   - Constructed `AuthorizedHttpFeedAdapter` instances were never closed in `execute_catalog_source_sync`, `.netloc.split(":")[0]` mishandled IPv6 hosts, `file_drop` did not enforce `.csv` / `is_file()` / optional `CATALOG_FILE_DROP_DIR`, and `get_due_schedules()` ignored `status == "cleared"` and `operational_status == "ENABLED"`. Fixed all four.

## Files Changed in Phase 13.16
- Modified: `mobile/app/(auth)/verify.tsx`, `backend/fashx/media/service.py`, `backend/fashx/catalog/acquisition/http_client.py`, `backend/fashx/catalog/acquisition/adapters/authorized_http_feed.py`, `backend/fashx/catalog/acquisition/automation_service.py`, `backend/fashx/catalog/operations/sync_schedule_service.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `mobile/__tests__/phase13_16_verify_recovery.test.tsx`, `tests/unit/test_phase13_16_media_and_catalog_hardening.py`, Phase 13.16 task/dev logs.
- Untouched: `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
