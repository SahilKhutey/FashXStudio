# Dev Log — Phase 13.14: App Boot Resilience, Root Gate Controls & Async JWKS Health Readiness

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Dead Forced-Update Button & Cold-Boot Spinner Hang (`mobile/app/_layout.tsx`):**
   - The `min_app_version` gate rendered a `TouchableOpacity` with no `onPress` handler, the maintenance gate had no retry control, and `supabase.auth.getSession()` lacked `try/catch/finally` (leaving `isLoading` permanently `true` if storage threw). Fixed all three while reusing the existing `apps.apple.com` / `play.google.com/store/apps` store convention from `app/(gates)/update-required.tsx`.
2. **Blocking JWKS Fetch & Defeated Key Cache (`backend/fashx/health/router.py`):**
   - `check_jwks_dependency` created a fresh `jwt.PyJWKClient(..., cache_keys=True)` on every `/health/ready` call and invoked `get_signing_keys()` synchronously inside an `async` handler. Cached the client with `@lru_cache(maxsize=4)` and offloaded `get_signing_keys` via `asyncio.to_thread(...)`.

## Files Changed in Phase 13.14
- Modified: `mobile/app/_layout.tsx`, `backend/fashx/health/router.py`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `mobile/__tests__/phase13_14_root_gates.test.tsx`, `tests/unit/test_phase13_14_health_jwks_async.py`, Phase 13.14 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
