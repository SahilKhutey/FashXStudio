# FashXStudio: Program Master Roadmap (Phases 0 – 13)

- **Product:** FashXStudio — AI Personal Stylist & Virtual Try-On Platform (Merchant-First B2B2C Discovery)
- **Current Lifecycle Stage:** **Phase 13.1–13.28 — Full Build Verification, OpenAPI Sync, Multi-Merchant Portal, AWS Validator Fix, Worker/Job/Feed/Fit/Camera Hardening, Budget Kill-Switch/Buy-Click, Release Config Redaction, Shopify Client/Pagination/Mapper, Export/Support/Widget v2 & Backend Hardening, Zero-`B110` Backend Hygiene, Retention/Erasure/FASHN/Preview/Consent/Verify/Boot/Gate/Health/Client/Upload/Media/Catalog/CORS/Webhook/Analytics/Identity Hardening & Self-Serve Merchant Portal** (Real-world pilot & cloud deployment pending)
- **Last Updated:** 2026-12-24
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

Phase 13: Commercial Validation & MVP Stabilization (13.1–13.9 Active) ── [feat/phase13-mvp-reconciliation]
  ↳ 13.1: Branch reconciliation, Trivy/Dockerfile/ECS alignment, VTO outbox/consent parity, automated Shopify/catalog sync, mobile shopper fixes
  ↳ 13.2: Multi-provider issuer parity on /account/*, mobile /fit-profile + consent/unit controls, PDP Fit Guidance/Save/photo recovery, Settings retake & upload 401 refresh
  ↳ 13.3: PDP ProductSizeChart + unit toggle, active Try-On cancel UI, Explore save error handling & Try On shortcut, staging-validation role guard
  ↳ 13.4: Post-onboarding /profile route + error recovery + Settings link, Looks Cancelled state & filter, Closet removal error banner
  ↳ 13.5: PDP buy-error UX, /wardrobe/looks/create gating, prod Supabase env guard, real merchant image/catalog/ingestion queries, fail-closed catalog stubs, prod visual_router gate, merchant-portal OIDC /callback & auth guard
  ↳ 13.6: Mobile Explore faceted filter modal & Closet filter/try-on shortcut; self-serve 5-page merchant-portal/ (build/tests unrun locally: node_modules & package-lock.json absent)
  ↳ 13.7: Feed multi-page cursor pagination + 401 UUID guard + tryon_supported metadata passthrough; Explore keepPreviousData & persistent header; Feed fixed useSignal Undo + fail-closed tryOnSupported; Looks mock badge & View Garment; Try-On save error + View Garment & Shop
  ↳ 13.8: Onboarding PUT /profile/me/category-sizes persistence, StyleQuiz retry/save error, capture user_id fallback, Settings error truth & typed dismissible notices, PDP Back to Explore & consent recovery (45 Jest suites / 278 tests passed)
  ↳ 13.9: Shared parse_principal_uuid 401 hardening on me/commerce_wardrobe/search routers, search error hygiene, merchant-portal logout/expiry tenant cache clear (7 passed backend tests)
  ↳ 13.10: Buy-click inactive/takedown offer rejection, account _optional_user_uuid, pilot/tryon/feed UUID parity, Bandit B110 outbox warning log (32 passed + 98 passed tryon lifecycle suites)
  ↳ 13.11: Remaining admin/B2B UUID 401 hardening (b2b auth/tenants, catalog ops/metrics B110 cleanup; zero unguarded calls remain; 19 passed combined Phases 13.7–13.11 + route snapshot)
  ↳ 13.12: Shopify inventory webhook takedown/delisted resurrection guard, app/scopes_update scope sync, widget analytics secret fail-closed prod guard & blank token 401 (10 passed with tests/analytics/merchant)
  ↳ 13.13: CORS allow_headers fix for merchant-portal/B2B/widget (Accept, X-Merchant-ID, X-Tenant-ID, X-Widget-Session) + full non-DB security sweep (138 passed, 1 skipped)
  ↳ 13.14: RootLayout cold-boot try/catch/finally, maintenance retry & forced-update store button (46 Jest suites / 281 tests); cached async JWKS /health/ready check (3 passed)
  ↳ 13.15: api() caller AbortSignal forwarding; upload.ts UploadError, 45s timeout/abort handlers, trailing-slash & userId encoding (47 Jest suites / 283 tests; Android bundle 1676 modules / 4.9MB HBC)
  ↳ 13.16: VerifyScreen missing-email recovery (48 Jest suites / 285 tests); media orphan cleanup & deferred deletion metric; catalog IPv4-mapped IPv6 SSRF unwrap, redirect/cursor/health/adapter-close/file_drop/schedule-clearance hardening (39 passed with catalog & route snapshot)
  ↳ 13.17: PhotoPreview error banner + UploadError/quota messages; Consent getErrorMessage/config retry/browser catch (49 Jest suites / 287 tests; Android bundle 1676 modules / 4.9MB HBC); ImageInspector EXIF warning (0 Bandit B110 across core backend modules; 1 passed)
  ↳ 13.18: DPDP outbox erasure retry/backoff & fail-loud execute_storage_erasure_task; FashnApiAdapter pre-submit concurrency cap, non-JSON guard, SSRF credential/port check & close(); image fetcher redirect hygiene (51 passed + 1 xfailed combined, 4 passed re-run)
  ↳ 13.19: Retention saved-wardrobe cascade guard & dedupe; prepare_photo EXIF None fix; final 6 B110 catches cleared (0 Bandit B110 across entire backend/fashx/; 18 passed with retention/MVP6/route snapshot)
  ↳ 13.20: Storefront widget v2 hardened (18318B < 45KB: HTTPS guards, UUID fallback, invalid-file reset, upload dedupe, session restart, quiet destroy; Node VM ok, 6 passed with Phase 10 E2E & route snapshot) + legacy v1 XSS/fake-fallback cleanup; Bandit -ll (91084 LOC): 0 High, 3 Low-conf B608
  ↳ 13.21: Widget backend offer_id 422 guard, upload idempotency & post-EXIF dims, TryOnArtifact.result_key lookup fix, MerchantProductPayload HTTPS image_url guard (7 passed combined, 4 passed re-run)
  ↳ 13.22: Export CSV newline/whitespace formula & orphan cleanup, expired export commit, bounded support list (1..200), expired widget session flush, recursive analytics context redaction (21 passed combined, 4 passed re-run)
  ↳ 13.23: Shopify Retry-After HTTP-date/malformed parsing, non-object JSON guard, maximum_delay backoff cap (42 passed with tests/commerce/, automated sync & route snapshot) + portal export status/stale-link & *.myshopify.com validation
  ↳ 13.24: Shopify pagination cursor-cycle/max_pages guards & mapper HTTPS/handle/qty hardening (12 passed with tests/commerce/shopify/ & route snapshot)
  ↳ 13.25: release_config DB/Redis error credential redaction (18 passed with FASHN live provider & route snapshot) + portal Overview "Today" range & persistent header fix
  ↳ 13.26: TryOnBudgetService kill-switch/amount guards & EXCEEDED transition + buy-click non-443 port & duplicate query-param preservation (29 passed with buy-click/retailer/affiliate/route snapshot suites)
  ↳ 13.27: Worker adapter.close() cleanup, process_job terminal/ambiguous skip & non-retryable submit fail, feed neutral undertone/in-stock offer/top_k bounds, fit missing-chest/BODY ease/case-insensitive sizes/zero-bound check (10 passed + 7 passed feed/snapshot), CameraCapture missing-uri & permission/settings error feedback (50 Jest suites / 290 tests), portal client URL/error normalization (unbuilt locally)
  ↳ 13.28: Full build verification (ruff/mypy 1916 files/bandit/alembic heads/widgets v1+v2/expo-doctor 21/21/Android+iOS export/50 Jest suites 290 tests/integration 339 passed/non-unit 792 passed/unit 1954 passed; pip-audit flagged 3 pkgs), OpenAPI schema.d.ts sync, GET /merchant/dashboard/memberships + multi-merchant portal switcher/HTTPS guards/ErrorBoundary/Vitest (tsc=0 vitest=0 build=0, 6 tests, 105 modules), validate_environment.sh fail-loud fix
  ↳ Pending live gates: Postgres CI/alembic, merchant-portal lockfile/eslint/CI job, pip-audit upgrades, AWS staging deploy, Supabase JWKS, live FASHN API, signed merchant feed, physical devices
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
| **Phase 8** | Mobile MVP | Expo SDK 57 app, `expo-doctor` `21/21`, 50 Jest suites (290 tests), `tsc`/`eslint` clean, `schema.d.ts` synced via `openapi-typescript 7.13.0`, Android export (`1676 modules`, `4.9MB` HBC) & iOS export (`1582 modules`, `4.7MB` HBC), `CameraCapture` missing-`uri`/settings/permission error feedback, `PhotoPreview` error display & `Consent` error/config recovery, `VerifyScreen` missing-email recovery, `api()` abort forwarding & `upload.ts` `UploadError`/timeout/abort/URL hygiene, `RootLayout` boot/gate controls, onboarding size persistence & quiz recovery, Settings error truth, PDP consent/back recovery, Explore persistent header & facets, Feed Undo & fail-closed VTO flag, Looks mock badge & View Garment, Try-On save error & shop link, Closet filters/shortcut, `/profile`, `/fit-profile`, `/wardrobe/looks/create` gated | Simulator & Jest verified; physical Android/iOS device pending | `LOCAL` |
| **Phase 9** | Hardening & DPDP | Cascading erasure use case, worker VTO consent parity, multi-provider `/account/*` issuer parity | Code verified; external counsel review & live DB erasure unverified | `LOCAL` |
| **Phase 10** | Closed Pilot | Pre-registered pilot plan, metric calculation scripts | Simulated rehearsal in `_simulated/`; live pilot not run | `SIMULATED` |
| **Phase 11** | Strategy & Decision | 5-way decision model, B2B2C handoff ADR (ADR-0009) | Strategic analysis complete; market traction unverified | `PLANNING_TARGET` |
| **Phase 12** | Closed Pilot Prep & Readout | Pilot measurement specs, upload hardening (PR #39), admin readout API | Code/evaluators verified locally; real pilot sessions not conducted | `LOCAL` |
| **Phase 13** | MVP Stabilization & Validation | **13.1–13.28 Active:** Full build verification, OpenAPI drift fix, `GET /merchant/dashboard/memberships` + multi-merchant portal switcher/HTTPS guards/`ErrorBoundary`/Vitest (`tsc=0 vitest=0 build=0`), `validate_environment.sh` fail-loud fix, CI/ECS alignment, worker `adapter.close()` cleanup & `process_job` terminal/submit error guards, feed neutral undertone/in-stock offer/`top_k` bounds, fit missing-chest/`BODY` ease/case-insensitive sizes/zero-bound checks, `CameraCapture` error feedback & portal `client.ts` URL/error guards, `TryOnBudgetService` kill-switch/amount guards & `EXCEEDED` transition, buy-click port/query-param preservation, `release_config` DB/Redis credential redaction & portal Overview `"Today"`/header fix, Shopify pagination cycle/limit guards & mapper URL/edge/qty hardening, Shopify `Retry-After`/JSON/backoff cap & portal export/domain validation, CSV export/support/widget-session/event-redaction hardening, widget backend `offer_id`/idempotency/EXIF/`result_key` & `MerchantProductPayload` HTTPS URL validation, storefront widget v2 hardening & legacy v1 safety cleanup, retention saved-wardrobe cascade guard & `prepare_photo` EXIF `None` fix, zero Bandit `B110` across all of `backend/fashx/` (`0` High / `3` Low-conf `B608` in `91084` LOC), DPDP erasure outbox retry/backoff & fail-loud task, `FashnApiAdapter` pre-submit concurrency/JSON/SSRF/`close()`, image fetcher redirect hygiene, `PhotoPreview` error banner & `Consent` recovery, `VerifyScreen` recovery, `api()` abort forwarding & `upload.ts` resilience, media orphan cleanup & truthful deletion metrics, catalog SSRF/redirect/cursor/health/adapter-close/file_drop/schedule hardening, `RootLayout` boot/gates, cached async JWKS `/health/ready`, VTO dispatch & outbox logging, catalog sync, identity parity & full-surface `parse_principal_uuid` 401 hardening, buy-click & webhook takedown guards, `app/scopes_update` sync, widget analytics secret/token hardening, CORS portal/widget `allow_headers` fix, search error hygiene, Fit & Size Charts, `/profile`, Try-On cancel, stub removal, real merchant metrics, prod demo-router gate, OIDC portal + tenant cache clear, Explore/Closet/Feed/Looks/Try-On polish, feed pagination, onboarding/Settings/PDP hardening & 5-page self-serve `merchant-portal/` | Postgres `-m db`, `merchant-portal` build, AWS staging, live VTO, signed merchant, devices pending | `LOCAL` |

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
