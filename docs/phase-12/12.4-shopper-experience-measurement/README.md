# Phase 12.4 — Measure the Shopper Experience

> **Governance Status**: **SPECIFIED & AUDITED — LIVE PILOT MEASUREMENTS `NOT MEASURED` (`HOLD`)**
>
> Per `AGENTS.md` and `docs/release/gates.md`, **no real pilot shopper measurements or provider invoices exist yet**.
> All 16 metrics are mapped to existing FashXStudio source-of-truth tables (`events`, `tryon_jobs`, `pilot_participants`, `pilot_survey_responses`, `saved_looks`, `merchant_offers`, `pilot_feedback`) via `backend/fashx/pilot/metrics_definitions.py`, and all exports in `pilot-metrics/` are header-only templates.

## Source-of-Truth Audit (`P12-004-001`)

| Measurement Layer | Authoritative Repository Source | Status |
| :--- | :--- | :--- |
| Acquisition & activation | `backend/fashx/account/router.py`, `backend/fashx/pilot/router.py`, `backend/fashx/api/v1/me.py` | Implemented |
| Discovery & PDP engagement | `backend/fashx/analytics/application.py` (`AnalyticsService`), `events` ledger | Implemented |
| VTO lifecycle, latency & cost | `database/models/tryon.py` (`TryOnJob`: `created_at`, `provider_submitted_at`, `provider_completed_at`, `completed_at`, `failure_reason`, `idempotency_key`) | Implemented |
| Realism & garment preservation | `backend/fashx/pilot/schemas.py` (`TryonFirst`, `EndOfPilot`) | Implemented |
| Saved looks & merchant redirects | `backend/fashx/visual/`, `backend/fashx/commerce/shopify/redirect.py`, `backend/fashx/analytics/merchant/service.py` | Implemented |
| Frozen metric definitions | `backend/fashx/pilot/metrics_definitions.py` (`PHASE_12_4_METRIC_DEFINITIONS`) | Implemented |

## Document Index (`12.4.01`–`12.4.24`)

| ID | File | Purpose |
| :--- | :--- | :--- |
| `12.4.01` | [12.4.01-measurement-architecture.md](./12.4.01-measurement-architecture.md) | 5-layer architecture & 14 integrity rules |
| `12.4.02` | [12.4.02-event-taxonomy.md](./12.4.02-event-taxonomy.md) | Server-timestamped, deduplicated event sources |
| `12.4.03` | [12.4.03-metric-definitions.md](./12.4.03-metric-definitions.md) | Frozen `12.4.v1` definitions & denominators |
| `12.4.04` | [12.4.04-registration-completion-report.md](./12.4.04-registration-completion-report.md) | Registration & verification (`NOT MEASURED`) |
| `12.4.05` | [12.4.05-onboarding-completion-report.md](./12.4.05-onboarding-completion-report.md) | Required vs optional onboarding (`NOT MEASURED`) |
| `12.4.06` | [12.4.06-time-to-first-product-report.md](./12.4.06-time-to-first-product-report.md) | Time to first meaningful product (`NOT MEASURED`) |
| `12.4.07` | [12.4.07-product-detail-engagement-report.md](./12.4.07-product-detail-engagement-report.md) | PDP engagement & attribution (`NOT MEASURED`) |
| `12.4.08` | [12.4.08-vto-initiation-report.md](./12.4.08-vto-initiation-report.md) | VTO entry vs durable job initiation (`NOT MEASURED`) |
| `12.4.09` | [12.4.09-vto-completion-report.md](./12.4.09-vto-completion-report.md) | Valid non-mock VTO completion (`NOT MEASURED`) |
| `12.4.10` | [12.4.10-vto-failure-analysis-report.md](./12.4.10-vto-failure-analysis-report.md) | Standardized VTO failure taxonomy (`NOT MEASURED`) |
| `12.4.11` | [12.4.11-vto-inference-latency-report.md](./12.4.11-vto-inference-latency-report.md) | Queue, provider, output & total P50/P90/P95 (`NOT MEASURED`) |
| `12.4.12` | [12.4.12-vto-realism-rating-report.md](./12.4.12-vto-realism-rating-report.md) | Realism ratings & G3 `>= 3.5/5` guard (`NOT MEASURED`) |
| `12.4.13` | [12.4.13-garment-preservation-report.md](./12.4.13-garment-preservation-report.md) | Garment preservation & distortions (`NOT MEASURED`) |
| `12.4.14` | [12.4.14-saved-look-rate-report.md](./12.4.14-saved-look-rate-report.md) | Persistent saved-look conversion (`NOT MEASURED`) |
| `12.4.15` | [12.4.15-merchant-redirect-report.md](./12.4.15-merchant-redirect-report.md) | Authorized merchant redirect rate (`NOT MEASURED`) |
| `12.4.16` | [12.4.16-return-visit-report.md](./12.4.16-return-visit-report.md) | Meaningful return visits (`NOT MEASURED`) |
| `12.4.17` | [12.4.17-week-two-retention-report.md](./12.4.17-week-two-retention-report.md) | Day-14 cohort retention (`NOT YET MEASURABLE`) |
| `12.4.18` | [12.4.18-shopper-support-report.md](./12.4.18-shopper-support-report.md) | Support demand & SLA (`NOT MEASURED`) |
| `12.4.19` | [12.4.19-cost-per-completed-vto-report.md](./12.4.19-cost-per-completed-vto-report.md) | Actual VTO cost accounting (`NOT MEASURED`) |
| `12.4.20` | [12.4.20-dashboard-specification.md](./12.4.20-dashboard-specification.md) | Consolidated KPI dashboard & reporting rules |
| `12.4.21` | [12.4.21-metric-test-plan.md](./12.4.21-metric-test-plan.md) | `MET-001`–`MET-030` & cost test plan |
| `12.4.22` | [12.4.22-test-execution-report.md](./12.4.22-test-execution-report.md) | Local audit test output & unverified runs |
| `12.4.23` | [12.4.23-data-quality-and-limitations.md](./12.4.23-data-quality-and-limitations.md) | Denominators, exclusions & sample caveats |
| `12.4.24` | [12.4.24-phase-12.4-acceptance-report.md](./12.4.24-phase-12.4-acceptance-report.md) | Phase 12.4 exit gate checklist (`HOLD`) |
