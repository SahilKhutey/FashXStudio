# Phase 12.3 — Run Real Usage Sessions

> **Governance Status**: **SPECIFIED & AUDITED — LIVE USAGE SESSIONS NOT STARTED (`HOLD`)**
>
> Per `AGENTS.md` and `docs/release/gates.md`, **no real usage sessions or participant observations have been executed yet**.
> All session counts, task success rates, VTO realism ratings, complaint counts, and fit-expectation rates remain **`NOT MEASURED`**.
>
> **No PII, raw photographs, or simulated session records are committed to this repository.** All registers in `pilot-research/` are header-only templates.

## Infrastructure Audit Mapping (`P12-003-001`)

| Phase 12.3 Capability | Existing Repository Module / Endpoint | Status |
| :--- | :--- | :--- |
| Qualitative bug/privacy/praise feedback | `backend/fashx/pilot/router.py` (`POST /pilot/feedback`, `PilotFeedbackRequest`) | Implemented |
| Triggered pilot surveys (`tryon_first`, `feed_day5`, `end_of_pilot`) | `backend/fashx/pilot/router.py` (`GET /pilot/surveys/pending`, `POST /pilot/survey`) | Implemented |
| Strict survey schemas (`extra="forbid"`, `Likert` 1–5) | `backend/fashx/pilot/schemas.py` (`TryonFirst`, `FeedDay5`, `EndOfPilot`) | Implemented |
| VTO job lifecycle & quality eval | `backend/fashx/tryon/`, `database/models/tryon.py` (`TryOnJob`) | Implemented |
| Saved looks / wardrobe | `backend/fashx/visual/` | Implemented |
| Merchant redirect & attribution | `backend/fashx/commerce/shopify/redirect.py` (`create_merchant_redirect`) | Implemented |
| G3 human realism release gate | `docs/release/gates.md` (`>= 3.5/5.0` mean; `P95 <= 45s`) | Governing threshold |

## Document Index (`12.3.01`–`12.3.22`)

| ID | File | Purpose |
| :--- | :--- | :--- |
| `12.3.01` | [12.3.01-session-research-protocol.md](./12.3.01-session-research-protocol.md) | Session mix (`12–15` moderated, unmoderated, interviews) & procedure |
| `12.3.02` | [12.3.02-participant-task-instructions.md](./12.3.02-participant-task-instructions.md) | Neutral, non-leading task prompts (`12.3.1`–`12.3.15`) |
| `12.3.03` | [12.3.03-moderator-guidelines.md](./12.3.03-moderator-guidelines.md) | Non-coaching rules (`12.3.16`) & assistance classification |
| `12.3.04` | [12.3.04-observation-framework.md](./12.3.04-observation-framework.md) | Factual vs interpretive logging, taxonomy & formulas |
| `12.3.05` | [12.3.05-product-discovery-evaluation.md](./12.3.05-product-discovery-evaluation.md) | Search, product card & PDP comprehension (`12.3.1`–`12.3.3`, `12.3.11`) |
| `12.3.06` | [12.3.06-photo-upload-evaluation.md](./12.3.06-photo-upload-evaluation.md) | Photo capture, guidance, framing & upload friction (`12.3.4`) |
| `12.3.07` | [12.3.07-camera-permission-evaluation.md](./12.3.07-camera-permission-evaluation.md) | Permission states, denials & gallery fallback (`12.3.5`) |
| `12.3.08` | [12.3.08-vto-waiting-evaluation.md](./12.3.08-vto-waiting-evaluation.md) | Queue/processing truth, delays & abandonment (`12.3.6`) |
| `12.3.09` | [12.3.09-vto-result-rating-framework.md](./12.3.09-vto-result-rating-framework.md) | 5-point realism, usefulness & satisfaction (`12.3.7`, G3 alignment) |
| `12.3.10` | [12.3.10-garment-preservation-evaluation.md](./12.3.10-garment-preservation-evaluation.md) | Garment fidelity by category (`12.3.8`) |
| `12.3.11` | [12.3.11-image-quality-complaints.md](./12.3.11-image-quality-complaints.md) | Controlled 11-code visual defect taxonomy (`12.3.9`) |
| `12.3.12` | [12.3.12-fit-expectation-evaluation.md](./12.3.12-fit-expectation-evaluation.md) | Physical-fit misunderstanding evaluation (`12.3.10`) |
| `12.3.13` | [12.3.13-wardrobe-and-redirect-evaluation.md](./12.3.13-wardrobe-and-redirect-evaluation.md) | Save/wardrobe persistence & merchant redirect (`12.3.12`–`12.3.13`) |
| `12.3.14` | [12.3.14-technical-incident-procedure.md](./12.3.14-technical-incident-procedure.md) | Incident schema, P0–P3 triage & escalation (`12.3.14`) |
| `12.3.15` | [12.3.15-participant-feedback-questionnaire.md](./12.3.15-participant-feedback-questionnaire.md) | Open suggestions & `PilotFeedbackRequest` mapping (`12.3.15`) |
| `12.3.16` | [12.3.16-privacy-and-evidence-handling.md](./12.3.16-privacy-and-evidence-handling.md) | Pseudonymous IDs, consent gating & zero-PII rules |
| `12.3.17` | [12.3.17-test-plan.md](./12.3.17-test-plan.md) | `OBS-001`–`OBS-030` & dry-run protocol validation |
| `12.3.18` | [12.3.18-test-execution-report.md](./12.3.18-test-execution-report.md) | Local audit test output & unverified live runs |
| `12.3.19` | [12.3.19-usage-session-report.md](./12.3.19-usage-session-report.md) | Task completion & assistance baseline (`NOT MEASURED`) |
| `12.3.20` | [12.3.20-vto-human-quality-report.md](./12.3.20-vto-human-quality-report.md) | VTO realism & preservation baseline (`NOT MEASURED`) |
| `12.3.21` | [12.3.21-usability-issues-and-prioritization.md](./12.3.21-usability-issues-and-prioritization.md) | P0–P3 findings ledger (`NONE RECORDED YET`) |
| `12.3.22` | [12.3.22-phase-12.3-acceptance-report.md](./12.3.22-phase-12.3-acceptance-report.md) | Phase 12.3 exit gate checklist (`HOLD`) |
