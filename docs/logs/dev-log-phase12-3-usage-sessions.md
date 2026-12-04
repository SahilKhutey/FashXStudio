# Dev Log — Phase 12.3: Real Usage Sessions

## Instrumentation & Protocol Audit (`P12-003-001`)
- Reused existing pilot feedback and survey endpoints in `backend/fashx/pilot/router.py`:
  - `POST /pilot/feedback` (`PilotFeedbackRequest`: `kind`, `message`, allowlisted `context` keys `{"screen", "app_version", "job_id"}`)
  - `GET /pilot/surveys/pending` (`tryon_first` gated on completed `TryOnJob`, `feed_day5` gated on `joined_at <= now - 5d`, `end_of_pilot` gated on `END_SURVEY_OPEN`)
  - `POST /pilot/survey` (`TryonFirst`, `FeedDay5`, `EndOfPilot` with `extra="forbid"` and `409` duplicate guard)
- Preserved `docs/release/gates.md` Gate `G3` (`3.5/5.0` human realism threshold) and `G6` (`>= 75%` acceptable realism).

## Verification Commands & Outputs
```text
python scripts/docs_lint.py
docs lint ok

ruff check tests/phase_12
All checks passed!

mypy tests/phase_12
mypy.ini: note: unused section(s): [mypy-workers.*], [mypy-schemas.visual.*], [mypy-eval.*]
Success: no issues found in 4 source files

python -m pytest --noconftest tests/phase_12/ -q -p no:cacheprovider
15 passed in 3.08s
```
