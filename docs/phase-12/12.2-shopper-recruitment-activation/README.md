# Phase 12.2 — Recruit and Activate Shoppers

> **Governance Status**: **SPECIFIED & AUDITED — RECRUITMENT & LIVE ACTIVATION ON HOLD**
>
> Per `AGENTS.md` and `docs/release/gates.md`, **no real shoppers may be invited or activated** until Phase 11 release gates (`G1–G5`) are verified, a pilot merchant is authorized (`12.1.02`), the VTO vendor DPA (`G5`) is executed, and participant consent (`12.1.11` / `12.2.03`) is approved.
>
> **No PII or simulated participant records are stored in this repository.** All registers in `pilot-operations/` are header-only templates.

## Infrastructure Audit Mapping (`P12-002-001`)

| Phase 12.2 Capability | Existing Repository Module / Route | Status |
| :--- | :--- | :--- |
| Pilot invite redemption & cohort enrollment | `backend/fashx/pilot/router.py` (`POST /pilot/join`, `PilotInvite`, `PilotParticipant`) | Implemented |
| Account provisioning & profile | `backend/fashx/account/router.py` (`/account/provision`, `/account/me`) | Implemented |
| Consent & onboarding status | `backend/fashx/api/v1/me.py` (`REQUIRED_CONSENTS`, `consent_ok`), `backend/fashx/api/v1/onboarding.py` | Implemented |
| Session & validation analytics | `backend/fashx/analytics/router.py` (`/api/v1/analytics/session-events`, `/validation`) | Implemented |
| Merchant attribution analytics | `backend/fashx/analytics/merchant/service.py` | Implemented |
| Outbound merchant redirect | `backend/fashx/commerce/shopify/redirect.py` (`create_merchant_redirect`, `validate_merchant_url`) | Implemented |
| Account deletion & photo erasure | `backend/fashx/application/erasure.py` | Implemented |

## Document Index (`12.2.01`–`12.2.16`)

| ID | File | Purpose |
| :--- | :--- | :--- |
| `12.2.01` | [12.2.01-recruitment-strategy.md](./12.2.01-recruitment-strategy.md) | Recruitment channels, cohort buffer (`40–50` vs G6 `20–40`) |
| `12.2.02` | [12.2.02-eligibility-criteria.md](./12.2.02-eligibility-criteria.md) | Eligibility checklist & controlled reason codes |
| `12.2.03` | [12.2.03-participant-consent.md](./12.2.03-participant-consent.md) | Purpose-separated consent & `REQUIRED_CONSENTS` mapping |
| `12.2.04` | [12.2.04-participant-segmentation.md](./12.2.04-participant-segmentation.md) | Optional evaluation segments & non-inference safeguards |
| `12.2.05` | [12.2.05-device-recording.md](./12.2.05-device-recording.md) | Device/OS/app-version recording (`JoinPilotRequest.os`, `app_version`) |
| `12.2.06` | [12.2.06-invitation-workflow.md](./12.2.06-invitation-workflow.md) | Single-use SHA-256 invite lifecycle (`PilotInvite`) |
| `12.2.07` | [12.2.07-registration-activation.md](./12.2.07-registration-activation.md) | Account provisioning & deduplicated registration funnel |
| `12.2.08` | [12.2.08-onboarding-tracking.md](./12.2.08-onboarding-tracking.md) | Required vs optional onboarding milestones |
| `12.2.09` | [12.2.09-pilot-event-taxonomy.md](./12.2.09-pilot-event-taxonomy.md) | Discovery, VTO, saved-look, and redirect event rules |
| `12.2.10` | [12.2.10-activation-dashboard.md](./12.2.10-activation-dashboard.md) | Restricted internal funnel metrics (`NOT MEASURED`) |
| `12.2.11` | [12.2.11-participant-support-procedure.md](./12.2.11-participant-support-procedure.md) | Stuck-participant triggers & non-pressured follow-up |
| `12.2.12` | [12.2.12-privacy-and-data-handling.md](./12.2.12-privacy-and-data-handling.md) | Zero-PII analytics, withdrawal & erasure controls |
| `12.2.13` | [12.2.13-test-plan.md](./12.2.13-test-plan.md) | `PILOT-201`–`PILOT-228` acceptance test mapping |
| `12.2.14` | [12.2.14-test-execution-report.md](./12.2.14-test-execution-report.md) | Local audit check results & unverified live-run items |
| `12.2.15` | [12.2.15-participant-funnel-report.md](./12.2.15-participant-funnel-report.md) | Funnel baseline (`NOT MEASURED` across all stages) |
| `12.2.16` | [12.2.16-phase-12.2-acceptance-report.md](./12.2.16-phase-12.2-acceptance-report.md) | Phase 12.2 exit gate checklist (`HOLD`) |
