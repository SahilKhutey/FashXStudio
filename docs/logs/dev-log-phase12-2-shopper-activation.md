# Dev Log — Phase 12.2: Shopper Recruitment & Activation

## Infrastructure Audit Findings (`P12-002-001`)
- Avoided duplicating existing subsystems by mapping Phase 12.2 directly to implemented repository modules:
  - **Invite & Cohort Enrollment**: `backend/fashx/pilot/router.py` (`POST /pilot/join`) already implements SHA-256 invite hashing (`hash_invite_code`), `FOR UPDATE` row locking on `PilotInvite`, uniform `404` responses to prevent invite enumeration, `409` duplicate-enrollment prevention, and `os` / `app_version` capture (`JoinPilotRequest`).
  - **Consent Gate**: `backend/fashx/api/v1/me.py` enforces `REQUIRED_CONSENTS = ("terms_and_privacy", "body_photo")` via `consent_ok(consents, version)`.
  - **Merchant Redirect Safety**: `backend/fashx/commerce/shopify/redirect.py` (`validate_merchant_url`, `create_merchant_redirect`) enforces HTTPS, approved host matching, port 443, and `MERCHANT_REDIRECT` permission before recording handoff events.
  - **Analytics & Erasure**: `backend/fashx/analytics/router.py`, `backend/fashx/analytics/merchant/service.py`, and `backend/fashx/application/erasure.py`.

## Verification Commands & Outputs
```text
python scripts/docs_lint.py
docs lint ok

ruff check tests/phase_12
All checks passed!

mypy tests/phase_12
mypy.ini: note: unused section(s): [mypy-workers.*], [mypy-schemas.visual.*], [mypy-eval.*]
Success: no issues found in 3 source files

python -m pytest --noconftest tests/phase_12/ -q -p no:cacheprovider
11 passed in 3.05s
```
