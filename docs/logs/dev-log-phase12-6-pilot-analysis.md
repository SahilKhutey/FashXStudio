# Dev Log — Phase 12.6: Analyze the Pilot

## Data Integrity & Analysis Contracts (`P12-006-001`)
- Implemented `backend/fashx/pilot/analysis_contracts.py`:
  - `deduplicate_events`: Priority (1) immutable `event_id`, (2) `idempotency_key`; preserves legitimate repeat shopper actions with distinct IDs (`PA-001`, `PA-002`).
  - `classify_population`: Strict isolation of `REAL_PILOT` (requires verified Phase 12.2 eligibility in `production`, excluding `INTERNAL_TEST`, `TEST_ACCOUNT`, `SYNTHETIC`, `STAGING`, and `UNKNOWN`).
  - `compute_percentile`: Individual-duration percentile calculation returning `None` when empty (`PA-013`, `PA-014`).
  - `PilotAnalysisRun`: Immutable reproducibility metadata linking `source_snapshot_id`, `source_commit_sha`, `metric_definition_version`, and `analysis_version`.

## Verification Commands & Outputs
```text
python scripts/docs_lint.py
docs lint ok

ruff check backend/fashx/pilot/analysis_contracts.py tests/phase_12
All checks passed!

mypy backend/fashx/pilot/analysis_contracts.py tests/phase_12
mypy.ini: note: unused section(s): [mypy-workers.*], [mypy-schemas.visual.*], [mypy-eval.*]
Success: no issues found in 8 source files

python -m pytest --noconftest tests/phase_12/ -q -p no:cacheprovider
28 passed in 3.10s
```
