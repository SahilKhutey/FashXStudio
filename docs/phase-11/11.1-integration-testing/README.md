# Phase 11.1 — Integration Testing

## Objective

Validate the complete FashXStudio platform across merchant, catalog, AI, shopper, VTO, wardrobe, redirect, analytics and privacy services.

## Scope

1. Merchant onboarding (`test_11_1_merchant_and_source.py`)
2. Source authorization (`test_11_1_merchant_and_source.py`)
3. Product ingestion (`test_11_1_catalog_pipeline.py`)
4. Product normalization (`test_11_1_catalog_pipeline.py`)
5. Product image retrieval (`test_11_1_catalog_pipeline.py`)
6. Product enrichment (`test_11_1_catalog_pipeline.py`)
7. Embedding generation (`test_11_1_catalog_pipeline.py`)
8. Product search (`test_11_1_catalog_pipeline.py`)
9. Shopper registration (`test_11_1_shopper_and_privacy.py`)
10. Profile creation (`test_11_1_shopper_and_privacy.py`)
11. Consent recording (`test_11_1_shopper_and_privacy.py`)
12. Photo upload (`test_11_1_shopper_and_privacy.py`)
13. VTO job creation (`test_11_1_vto_wardrobe_commerce.py`)
14. VTO provider execution (`test_11_1_vto_wardrobe_commerce.py`, `@pytest.mark.provider_live`)
15. VTO result storage (`test_11_1_vto_wardrobe_commerce.py`)
16. VTO result retrieval (`test_11_1_vto_wardrobe_commerce.py`)
17. Saved looks (`test_11_1_vto_wardrobe_commerce.py`)
18. Merchant redirect (`test_11_1_vto_wardrobe_commerce.py`)
19. Merchant analytics (`test_11_1_vto_wardrobe_commerce.py`)
20. Account deletion (`test_11_1_shopper_and_privacy.py`)

## Required test layers

- Unit
- Internal integration
- External integration
- End-to-end

## Required environments

- Isolated PostgreSQL
- Isolated Redis/Valkey
- Private staging storage
- Commerce sandbox or authorized merchant
- Identity provider test environment
- Approved VTO provider test environment
- Embedding provider test environment

## Status

LOCAL_IMPLEMENTED — local contract and service-boundary integration suite implemented (`tests/phase_11/`); staging PostgreSQL, Redis, S3, Cognito, Shopify Dev Store, and live VTO provider execution remain `PENDING` / `BLOCKED` in this local environment.
