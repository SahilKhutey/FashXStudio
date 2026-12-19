# Dev Log — Phase 13.15: API AbortSignal Forwarding & Photo Upload Resilience

- **Date:** 2026-12-18
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Dropped Caller `AbortSignal` (`mobile/src/api/client.ts`):**
   - `requestOnce` created an internal `AbortController` for the timeout timer and passed `controller.signal` to `fetch`, ignoring `init.signal` from callers such as TanStack Query. Added an `onExternalAbort` listener (plus immediate abort check if `externalSignal.aborted`) and removed the listener in `finally` to prevent leaks.
2. **Untyped Upload Throws, Missing Timeout/Abort Handlers & Unnormalized URL (`mobile/src/lib/upload.ts`):**
   - `sendUploadOnce` had no `timeout`, `ontimeout`, or `onabort` handlers, interpolated `env.apiUrl` and `userId` directly (risking double slashes or unencoded path segments), and `uploadPhoto` threw raw JSON objects (`retry.body?.error || retry.body` / `first.body?.error || first.body`) instead of `Error` instances. Introduced `UploadError` and `toUploadError(status, body)`, normalized `env.apiUrl` and `encodeURIComponent(userId)`, and added `x.timeout = 45_000`, `ontimeout`, `onabort`, and `UploadError` wrapping on `onerror`.

## Files Changed in Phase 13.15
- Modified: `mobile/src/api/client.ts`, `mobile/src/lib/upload.ts`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `mobile/__tests__/phase13_15_client_and_upload_resilience.test.ts`, Phase 13.15 task/dev logs.
- Untouched: `backend/`, `merchant-portal/`, `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
