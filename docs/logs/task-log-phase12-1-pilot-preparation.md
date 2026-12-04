# Task Log — Phase 12.1: Closed Pilot Preparation

- **Branch**: `feat/phase04.5-photo-upload`
- **Baseline Commit**: `8fe9b3e78a2baa6f14b1a041c37894fdb461ccf1`
- **Overall Status**: `PREPARATION COMPLETE — LIVE PILOT ON HOLD`

## Completed Tasks
1. Created the 19-file Phase 12.1 pilot-preparation governance pack under `docs/phase-12/12.1-pilot-preparation/`:
   - `README.md`, `12.1.01-merchant-selection-record.md`, `12.1.02-merchant-pilot-authorization.md`, `12.1.03-data-and-image-permission-matrix.csv`, `12.1.04-pilot-category-scope.md`, `12.1.05-feed-validation-report.md`, `12.1.06-merchant-test-environment-acceptance.md`, `12.1.07-pilot-timeline-and-milestones.md`, `12.1.08-success-metrics-and-measurement-plan.md`, `12.1.09-support-and-responsibility-matrix.md`, `12.1.10-participant-recruitment-plan.md`, `12.1.11-participant-consent.md`, `12.1.12-participant-quick-start-guide.md`, `12.1.13-shopper-questionnaire.md`, `12.1.14-merchant-questionnaire.md`, `12.1.15-support-contact-and-ticketing.md`, `12.1.16-incident-response-runbook.md`, `12.1.17-pilot-release-freeze-record.md`, `12.1.18-pilot-release-manifest.json`.
2. Added fail-closed pre-pilot readiness verification tests in `tests/phase_12/test_12_1_pilot_readiness.py` (with `tests/phase_12/__init__.py`).
3. Verified all checks locally:
   - `python scripts/docs_lint.py` -> `docs lint ok`
   - `ruff check tests/phase_12` -> `All checks passed!`
   - `mypy tests/phase_12` -> `Success: no issues found in 2 source files`
   - `python -m pytest --noconftest tests/phase_12/ -q -p no:cacheprovider` -> `6 passed in 2.82s`

## Remaining Unverified / External Blockers (Must Complete Before Live Pilot)
- Release gates **G1–G6** in `docs/release/gates.md` remain `NOT MEASURED` (`docs/evidence/` has no real-run evidence cards).
- Real pilot merchant selection (`12.1.01`), signed written authorization (`12.1.02`), live feed validation (`12.1.05`), and staging acceptance (`12.1.06`) remain `PENDING` / `NOT VERIFIED`.
- Legal review of participant consent (`12.1.11`), physical-device release builds (`12.1.17`, `12.1.18`), and executed VTO vendor DPA (`G5`) remain `PENDING`.
