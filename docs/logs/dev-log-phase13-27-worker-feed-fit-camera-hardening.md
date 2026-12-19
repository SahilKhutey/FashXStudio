# Dev Log — Phase 13.27: Worker Adapter Cleanup, Job State Guards, Feed Honesty, Fit Basis & Camera/Portal Hardening

- **Date:** 2026-12-19
- **Branch:** `feat/phase13-mvp-reconciliation`
- **Discovery:**
  1. `run_tryon_job` in `backend/fashx/workers/app.py` instantiated `FashnApiAdapter` on every Celery invocation without calling `adapter.close()`, leaking `httpx.Client` pools.
  2. `ProcessTryOnJobUseCase.execute` overwrote terminal/ambiguous statuses (`cancelled`, `failed`, `submission_unknown`) to `preprocessing` on redelivery, and caught non-retryable `TryOnError` submit rejections (`provider_auth`, `provider_credits`, `bad_input`) as `submission_unknown`.
  3. `GenerateFeedUseCase.execute` fabricated `undertone = "warm"` whenever `active_photo` existed and blindly selected `offers[0]` regardless of stock or sync recency; `PersonalizedRanker.rank_and_diversify` returned 1 item for `top_k <= 0`.
  4. `FitRecommendationService.recommend` subtracted `Decimal("0")` when `chest_cm` was `None`, hardcoded `Decimal("6.0")` target ease for `BODY`-basis charts, matched `available_sizes` case-sensitively, and `_size_ranges_from_chart` used truthiness `or` for `minimum_cm`/`maximum_cm`.
  5. `CameraCapture.tsx` ignored missing `photo?.uri` from `takePictureAsync()` and left `Linking.openSettings()` / `requestPermission()` rejections unhandled without UI error feedback.
  6. `merchant-portal/src/api/client.ts` lacked `API_BASE` trailing-slash normalization, leading-slash path normalization, and object guards on `errObj.code`/`errObj.request_id`.
- **Changes & Refinements:**
  - Applied minimal fixes across the 6 production files and added `tests/unit/test_phase13_27_worker_feed_fit_hardening.py` and `mobile/__tests__/phase13_27_camera_capture.test.tsx`.
  - First `ruff` pass flagged unused `active_photo` in `generate_feed.py`; removed the redundant `get_active_photo` DB query and re-verified `ruff`/`mypy`.
  - First pytest run showed `SizeRange` Pydantic validation (`minimum_cm > 0`) rejects `Decimal("0")` rather than masking it behind `min_cm`; updated `test_size_ranges_from_chart_does_not_mask_zero_min_bound` to assert `ValidationError`.
  - First Jest run failed because `findAllByType(RN.Pressable)` did not match `onPress` in `react-test-renderer`; switched helper to `root.findAll((node) => typeof node.props.onPress === "function")`, and explicitly propagated `$LASTEXITCODE` past `Pop-Location`.
- **Verification:**
  - `ruff`: `All checks passed!`; `mypy`: `Success: no issues found in 5 source files`; `bandit -q -ll`: exit `0`.
  - `tests/unit/test_phase13_27_worker_feed_fit_hardening.py`: `10 passed, 2 warnings in 9.38s` (exit `0`).
  - `test_rc07_personalized_feed.py`, `test_mvp3_discovery_personalization.py`, `test_routes_snapshot.py`: `7 passed, 2 warnings in 13.33s` (exit `0`).
  - `test_provider_attempts_and_worker.py`, `test_fit_recommendations.py`, `test_compatibility_matrix.py`: passed in `task-3529` (`36 passed` of 37 alongside initial `test_phase13_27` failure fixed in `task-3544`).
  - Mobile `tsc --noEmit` + `eslint . --max-warnings 0`: exit `0`.
  - Mobile full Jest (`npx jest --runInBand`): `Test Suites: 50 passed, 50 total`, `Tests: 290 passed, 290 total`, `Time: 35.729 s` (exit `0`).
- **Remaining Blockers:**
  - `merchant-portal/` build/tests (`node_modules`/`package-lock.json` absent), Postgres/Redis/Docker (`-m db`, Alembic, `local_gate.sh`), GitHub Actions CI, AWS staging, Supabase JWKS, funded `FASHN_API_KEY`, signed merchant feed, and physical devices.
