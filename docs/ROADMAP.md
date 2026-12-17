# FashXStudio: Program Master Roadmap (Phases 0 – 13)

- **Product:** FashXStudio — AI Personal Stylist & Virtual Try-On Platform (Merchant-First B2B2C Discovery)
- **Current Lifecycle Stage:** **Phase 13.1–13.2 — MVP Reconciliation, Fit Intelligence & Multi-Provider Parity** (Real-world pilot & cloud deployment pending)
- **Last Updated:** 2026-12-07
- **Current Branch:** `feat/phase13-mvp-reconciliation`
- **Release Status:** **HOLD** (Phase 13.1 P0 fixes tested locally on SQLite; Postgres `-m db`, cloud deploy, live VTO, signed merchant feeds, and physical devices unverified per [docs/provenance.md](provenance.md))

---

## 1. Governance & Dual-Track Evaluation Model

To prevent rehearsal scenarios and synthetic benchmarks from being mistaken for achieved market traction, this roadmap tracks progress along two strictly independent dimensions:

1. **Engineering Implementation:** Architecture, repository code, swappable adapters, unit/integration tests, and CI automation.
2. **Real-World Evidence:** Real users, executed merchant agreements, live cloud infrastructure, paid vendor inference, and authentic commercial transactions.

---

## 2. Program Trajectory & Historical Milestones

```
Phase 0: Baseline & Repository Audit (Oct 2026) ────────────────────────── [Tag: v0.0-baseline]
  ↳ Ground-truth audit of dependencies, licenses, mock code, and technical debt

Phase 1: Honest Documentation & Restructure (Oct 2026) ─────────────────── [Tag: v0.1-docs]
  ↳ Single source of truth, quarantine of simulated rehearsal figures to docs/_simulated/

Phase 2: Codebase Unification & Package Hygiene (Oct 2026) ─────────────── [Tag: v0.2-unified]
  ↳ Elimination of duplicate app roots; canonical backend/fashx package

Phase 3: Security & Auth Spine (Oct 2026) ──────────────────────────────── [Tag: v0.3-auth]
  ↳ Default-deny API gateway, JWT verification, tenant/user ownership scopes

Phase 4: Persistence, Database & S3 Storage (Oct 2026) ─────────────────── [Tag: v0.4-persistence]
  ↳ PostgreSQL + pgvector schemas, Alembic migrations, S3 adapter (live cloud unverified)

Phase 5: Virtual Try-On Pipeline & Abstraction (Oct 2026) ──────────────── [Tag: v0.5-tryon]
  ↳ FASHN API adapter implemented; Mock adapter default; paid inference unverified

Phase 6: Catalog Ingestion & Normalization (Oct 2026) ─────────────────── [Tag: v0.6-catalog]
  ↳ Google Merchant XML/CSV parsers, dHash deduplication; live merchant feed unverified

Phase 7: Discovery Feed & Personalization (Oct 2026) ───────────────────── [Tag: v0.7-discovery]
  ↳ 11-feature vector scoring, MMR diversity ranking; human relevance ratings unverified

Phase 8: Mobile Client — React Native / Expo (Oct 2026) ────────────────── [Tag: v0.8-mobile-mvp]
  ↳ Expo SDK 57 iOS/Android app, Jest test suite (165 tests); physical hardware pending

Phase 9: Privacy Hardening & Governance Framework (Oct 2026) ───────────── [Tag: v0.9-pilot-ready]
  ↳ DPDP cascading erasure, fail-closed release gate engine; external legal sign-off unverified

Phase 10: Closed Pilot Framework & Rehearsal (Oct 2026) ────────────────── [Tag: v0.10-pilot-complete]
  ↳ Pre-registered pilot plan; 38-user metric rehearsal (quarantined simulated scenario)

Phase 11: Strategic Evaluation & Architecture Selection (Oct 2026) ─────── [Tag: v1.0-decision]
  ↳ Scorecard decision modeling (Path B B2B2C discovery handoff); commercial traction unverified

Phase 12: Closed Pilot Framework & Operator Readout (Nov–Dec 2026) ── [PR #39 + 2f17183]
  ↳ Pilot contracts, fail-closed evaluators, photo upload validation, and admin readout endpoints; real human pilot unrun

Phase 13: Commercial Validation & MVP Stabilization (13.1–13.5 Active) ── [feat/phase13-mvp-reconciliation]
  ↳ 13.1: Branch reconciliation, Trivy/Dockerfile/ECS alignment, VTO outbox/consent parity, automated Shopify/catalog sync, mobile shopper fixes
  ↳ 13.2: Multi-provider issuer parity on /account/*, mobile /fit-profile + consent/unit controls, PDP Fit Guidance/Save/photo recovery, Settings retake & upload 401 refresh
  ↳ 13.3: PDP ProductSizeChart + unit toggle, active Try-On cancel UI, Explore save error handling & Try On shortcut, staging-validation role guard
  ↳ 13.4: Post-onboarding /profile route + error recovery + Settings link, Looks Cancelled state & filter, Closet removal error banner
  ↳ 13.5: PDP buy-error UX, /wardrobe/looks/create gating, prod Supabase env guard, real merchant image/catalog/ingestion queries, fail-closed catalog stubs, prod visual_router gate, merchant-portal OIDC /callback & auth guard
  ↳ Pending live gates: Postgres CI/alembic, merchant-portal build/tests, AWS staging deploy, Supabase JWKS, live FASHN API, signed merchant feed, physical devices
```

---

## 3. Phase-by-Phase Status & Evidence Reconciliation

| Phase | Core Objective | Engineering Implementation Status | Real-World Evidence Status | Status Classification |
|:---|:---|:---|:---|:---:|
| **Phase 0** | Codebase Audit | Repository audit, dependency lockfiles | Verified in repository | `VERIFIED_ENGINEERING` |
| **Phase 1** | Docs Restructure | Honest STATUS.md, architecture ADRs | Clean documentation baseline | `VERIFIED_ENGINEERING` |
| **Phase 2** | Code Hygiene | Canonical `backend/fashx/` package | 1,058 unit tests passing | `VERIFIED_ENGINEERING` |
| **Phase 3** | Auth Spine | Gateway, local JWT verifier, RBAC | Local auth verified; external JWKS unverified | `LOCAL` |
| **Phase 4** | Real Storage | PostgreSQL models, Alembic migrations, S3 adapter | CI container verified; live cloud unverified | `LOCAL` |
| **Phase 5** | Try-On Engine | FASHN adapter, Mock adapter, watermark, quality gate | Mock default verified; real API inference unverified | `LOCAL` |
| **Phase 6** | Real Catalog | CSV/XML parsers, dHash deduplication, source registry | Local fixtures verified; live partner feed unverified | `LOCAL` |
| **Phase 7** | Discovery Feed | Constrained MMR ranker, 11-feature scoring | Synthetic personas verified; human ratings unverified | `LOCAL` |
| **Phase 8** | Mobile MVP | Expo SDK 57 app, 42 Jest suites (268 tests), `tsc`/`eslint` clean, `/profile`, `/fit-profile`, PDP fit/size chart/buy-error, try-on cancel, looks/closet & explore UX wired, `/wardrobe/looks/create` gated | Simulator & Jest verified; physical Android/iOS device pending | `LOCAL` |
| **Phase 9** | Hardening & DPDP | Cascading erasure use case, worker VTO consent parity, multi-provider `/account/*` issuer parity | Code verified; external counsel review & live DB erasure unverified | `LOCAL` |
| **Phase 10** | Closed Pilot | Pre-registered pilot plan, metric calculation scripts | Simulated rehearsal in `_simulated/`; live pilot not run | `SIMULATED` |
| **Phase 11** | Strategy & Decision | 5-way decision model, B2B2C handoff ADR (ADR-0009) | Strategic analysis complete; market traction unverified | `PLANNING_TARGET` |
| **Phase 12** | Closed Pilot Prep & Readout | Pilot measurement specs, upload hardening (PR #39), admin readout API | Code/evaluators verified locally; real pilot sessions not conducted | `LOCAL` |
| **Phase 13** | MVP Stabilization & Validation | **13.1–13.5 Active:** CI/ECS alignment, VTO dispatch, catalog sync, identity parity, Fit & Size Charts, `/profile`, Try-On cancel, stub removal, real merchant image/catalog/ingestion queries, prod demo-router gate & OIDC portal flow | Postgres `-m db`, `merchant-portal` build, AWS staging, live VTO, signed merchant, devices pending | `LOCAL` |

---

## 4. Phase 13 Workstreams: Future Planning Targets & Assumptions

*Note: The items below represent directional hypotheses and engineering plans. They are not completed achievements.*

### Pillar 1: Self-Serve Product & Merchant Integrations
- **Live Merchant Pilot (P0):** Onboard 1–3 real Indian fashion brands with documented metadata, image display, and AI try-on rights (ADR 0005).
- **Merchant Storefront Widget:** Shadow DOM `<45KB` embeddable try-on widget with external merchant checkout handoff (ADR 0009).
- **Automated Catalog Ingestion:** Automated daily sync via scheduled GitHub Actions / Celery workers.

### Pillar 2: Scalable Compute & Infrastructure Hardening
- **Production AI Inference (P0):** Activate commercial FASHN API key with budget ceiling enforcement ($20.00/day).
- **Cloud Media Storage (P0):** Deploy S3/Cloudflare R2 bucket with automated artifact retention (48-hour guest TTL).
- **Managed Database (P0):** Managed PostgreSQL 16 instance with `pgvector` extension and automated backups.

### Pillar 3: Capital & Commercial Growth Hypotheses
- **Seed Fundraising Planning:** Institutional seed round target (₹3.5–5.0 Cr) conditional on authentic Pilot MVP validation.
- **Grant Applications:** Startup India Seed Fund Scheme (SISFS) non-dilutive grant tracking.
- **Target Commercial Capacity:** 50 live partner brands, ₹12,00,000 monthly recurring revenue ($1.44 Cr ARR target hypothesis).
