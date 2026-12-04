# Phase 12.1 — Pilot Preparation Pack

> **Governance Status**: **HOLD — NOT VERIFIED FOR LIVE PILOT LAUNCH**
>
> Phase 12.1 prepares the operational, legal-authorization, catalog-validation, participant-consent, support, incident-response, and release-freeze artifacts required before inviting any real merchant or shopper to a closed pilot.
>
> Per `AGENTS.md` and `docs/release/gates.md`, **no live pilot may start** until:
> 1. Release gates **G1–G6** in `docs/release/gates.md` have dated, human-verified evidence cards in `docs/evidence/`.
> 2. One real pilot merchant is selected (`12.1.01`) with a signed written authorization (`12.1.02`) and verified `CatalogAuthorizationEvaluator` permissions (`12.1.03`).
> 3. A real merchant feed (`12.1.05`) and merchant test/staging environment (`12.1.06`) are validated end-to-end.
> 4. Physical-device Android/iOS pilot builds are frozen (`12.1.17`, `12.1.18`) and participant consent (`12.1.11`) is approved.

## Entry Conditions (`12.1.0`)

| Prerequisite | Required Evidence | Current Repository Status |
| :--- | :--- | :--- |
| Release gates G1–G6 | Dated evidence cards in `docs/evidence/` against `docs/release/gates.md` | **NOT MEASURED / HOLD** |
| Security and privacy | Zero unresolved critical defects (Phase 11.3) | **Code & CI checks only; live staging NOT VERIFIED** |
| Real VTO provider | Executed vendor agreement/DPA and live-provider validation | **NOT VERIFIED** |
| Catalog authorization | Verified `CatalogAuthorizationEvidence` + `CatalogSourcePermission` | **PENDING (no pilot merchant signed)** |
| Mobile release candidate | Physical-device validation (Phase 11.5) | **PENDING (no device run recorded)** |
| Operations & backup/restore | RTO <= 4h drill evidence (G4) & rollback procedure | **NOT VERIFIED** |
| Cost controls | Per-user and global VTO limits, spend alerts, kill switches | **Code implemented; pilot thresholds PENDING** |

## Artifact Index (`12.1.01`–`12.1.18`)

| ID | Artifact | Purpose | Status |
| :--- | :--- | :--- | :--- |
| `12.1.01` | [12.1.01-merchant-selection-record.md](./12.1.01-merchant-selection-record.md) | Candidate scoring & selection record (`P12.1.001`) | `PENDING` |
| `12.1.02` | [12.1.02-merchant-pilot-authorization.md](./12.1.02-merchant-pilot-authorization.md) | Written merchant pilot authorization & legal scope | `PENDING` |
| `12.1.03` | [12.1.03-data-and-image-permission-matrix.csv](./12.1.03-data-and-image-permission-matrix.csv) | Mapped `CatalogPermissionCode` & processing matrix | `PENDING` |
| `12.1.04` | [12.1.04-pilot-category-scope.md](./12.1.04-pilot-category-scope.md) | Included/excluded categories & VTO quality criteria | `DRAFT` |
| `12.1.05` | [12.1.05-feed-validation-report.md](./12.1.05-feed-validation-report.md) | Live merchant feed schema, URL & image validation | `NOT VERIFIED` |
| `12.1.06` | [12.1.06-merchant-test-environment-acceptance.md](./12.1.06-merchant-test-environment-acceptance.md) | E2E merchant staging & attribution verification | `NOT VERIFIED` |
| `12.1.07` | [12.1.07-pilot-timeline-and-milestones.md](./12.1.07-pilot-timeline-and-milestones.md) | 4-week pilot schedule & Go/No-Go gates | `DRAFT` |
| `12.1.08` | [12.1.08-success-metrics-and-measurement-plan.md](./12.1.08-success-metrics-and-measurement-plan.md) | Pilot KPIs aligned to G6 & analytics schema | `DRAFT` |
| `12.1.09` | [12.1.09-support-and-responsibility-matrix.md](./12.1.09-support-and-responsibility-matrix.md) | RACI for FashXStudio & pilot merchant | `DRAFT` |
| `12.1.10` | [12.1.10-participant-recruitment-plan.md](./12.1.10-participant-recruitment-plan.md) | 20–40 shopper recruitment & cohort quotas | `DRAFT` |
| `12.1.11` | [12.1.11-participant-consent.md](./12.1.11-participant-consent.md) | Plain-language consent & DPDP withdrawal terms | `PENDING LEGAL REVIEW` |
| `12.1.12` | [12.1.12-participant-quick-start-guide.md](./12.1.12-participant-quick-start-guide.md) | Shopper onboarding & photo-capture guide | `DRAFT` |
| `12.1.13` | [12.1.13-shopper-questionnaire.md](./12.1.13-shopper-questionnaire.md) | Post-pilot shopper realism & UX survey | `DRAFT` |
| `12.1.14` | [12.1.14-merchant-questionnaire.md](./12.1.14-merchant-questionnaire.md) | Post-pilot merchant value & operations survey | `DRAFT` |
| `12.1.15` | [12.1.15-support-contact-and-ticketing.md](./12.1.15-support-contact-and-ticketing.md) | Support intake, SLA & escalation channels | `DRAFT` |
| `12.1.16` | [12.1.16-incident-response-runbook.md](./12.1.16-incident-response-runbook.md) | Kill switches, takedown routes & P1–P3 response | `READY FOR DRILL` |
| `12.1.17` | [12.1.17-pilot-release-freeze-record.md](./12.1.17-pilot-release-freeze-record.md) | Immutable commit, migration & build freeze record | `HOLD` |
| `12.1.18` | [12.1.18-pilot-release-manifest.json](./12.1.18-pilot-release-manifest.json) | Machine-readable pilot release manifest | `HOLD` |

## Verification Reference
- Automated pre-pilot readiness checks: `tests/phase_12/test_12_1_pilot_readiness.py`
- Release gate evaluator: `scripts/rc13/evaluate_release_gates.py` (fail-closed `HOLD` when any G1–G6 gate is unmeasured)
