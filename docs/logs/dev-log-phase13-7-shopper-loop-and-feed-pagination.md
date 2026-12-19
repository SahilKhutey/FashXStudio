# Dev Log — Phase 13.7: Shopper Loop Completion, Feed Pagination & Error-State Hardening

- **Date:** 2026-12-17
- **Branch:** `feat/phase13-mvp-reconciliation`

## Bugs Found & Fixed
1. **Dead Undo Flow in `useSignal()` (`mobile/src/features/feed/hooks.ts`):**
   - Initial Phase 13.7 Jest run (`task-2334`) failed with `1 failed, 43 passed, 44 total` (`2 failed, 272 passed, 274 total`):
     - `FeedScreen` test failed to render `"Hidden from your feed."` after pressing `Not interested` because `flushPending` depended on the unstable TanStack Query `mutation` object. Every re-render recreated `flushPending`, triggering the `useEffect` cleanup which flushed and cleared `pendingSignal` immediately. Fixed by destructuring stable `mutate` (`mutateSignal`).
     - `LooksScreen` test mock returned `{ items: [...], total: 2 }` instead of `TryOnJobListItem[]` expected by `useTryOnJobs`; fixed the test mock.
2. **Broken Feed Pagination (`backend/fashx/recommendation/feed_router.py`):**
   - `get_feed` passed `limit=limit` to `GenerateFeedCommand`, while `PersonalizedRanker.rank_and_diversify` stopped at `top_k=cmd.limit`. As a result, `has_more` was always `False` and page 2 could never load. Updated to fetch `min(offset + limit + 1, 201)` with `max_offset = 200` and compute `next_cursor` cleanly.
   - Added `try/except (ValueError, TypeError, AttributeError)` around `UUID(principal.user_id)` raising `unauthorized(...)` (`ApiError` 401), matching `record_feed_signal`.
3. **Test Suite Notes (Diagnosed Transparently):**
   - Running `tests/unit/test_phase13_7_feed_pagination_and_tryon_flag.py` initially failed with `TypeError: Principal.__init__() missing 1 required positional argument: 'subject'` and then `ApiError` vs `HTTPException`; fixed both test assertions and re-ran cleanly (`3 passed, 2 warnings in 3.86s`).
   - Running `tests/security/test_routes_snapshot.py` without `-m "not frozen"` failed `test_global_app_routes_match_snapshot_no_leak` (`Added routes (44)`) because `tests/conftest.py:36-37` enables `FASHX_ENABLE_FROZEN=1` unless `"not frozen"` is passed. Re-running with `-m "not frozen"` passed (`2 passed, 2 warnings in 8.01s`).
   - Python async `pytest` stalled inside the Windows sandbox and succeeded cleanly outside it (`BypassSandbox: true`); `ruff`, `mypy`, and `bandit` all ran inside the sandbox.

## Files Changed in Phase 13.7
- Modified: `backend/fashx/recommendation/feed_router.py`, `backend/fashx/recommendation/router.py`, `mobile/src/features/search/search.queries.ts`, `mobile/app/(tabs)/explore.tsx`, `mobile/src/features/feed/hooks.ts`, `mobile/app/(tabs)/feed.tsx`, `mobile/app/(tabs)/looks.tsx`, `mobile/app/tryon/[jobId].tsx`, `docs/STATUS.md`, `docs/ROADMAP.md`.
- Added: `tests/unit/test_phase13_7_feed_pagination_and_tryon_flag.py`, `mobile/__tests__/phase13_7_shopper_loop_polish.test.tsx`, Phase 13.7 task/dev logs.
- Untouched: `docs/evidence/`, `docs/provenance.md`, `docs/release/gates.md`, `database/`.
