# Phase 11.2 — End-to-End Test Scenarios

## Objective

Validate complete shopper, merchant, VTO and privacy workflows through the FashXStudio system.

## Scenario groups

### Shopper journey

1. Registration and onboarding
2. Product search
3. Product detail
4. Photo upload
5. VTO submission
6. Worker processing
7. Result retrieval
8. Saved look
9. Merchant redirect
10. Merchant analytics

### Privacy lifecycle

11. Consent withdrawal
12. Account deletion and personal-image erasure

### Merchant product removal

13. Merchant removes product
14. Product disappears from discovery
15. VTO blocked after authorization revocation

## Execution modes

- Automated E2E (`tests/phase_11/e2e/` non-live, non-destructive)
- Staging E2E (`FASHX_ENV=staging`)
- Controlled live-provider E2E (`E2E_LIVE_VTO=true`, `@pytest.mark.provider_live`)
- Destructive privacy E2E (`E2E_ALLOW_DESTRUCTIVE=true`, `@pytest.mark.destructive`)

## Status

LOCAL_IMPLEMENTED — local contract/workflow E2E tests implemented in `tests/phase_11/e2e/`; staging live-provider (`E2E_LIVE_VTO=true`), destructive disposable erasure (`E2E_ALLOW_DESTRUCTIVE=true`), and mobile staging builds remain `NOT RUN` / `BLOCKED`.
