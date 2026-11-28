# Phase 10.3 — Merchant Dashboard

## Objective
Build a real, tenant-aware merchant control panel and reporting API covering catalog health, ingestion runs, image processing, VTO analytics & latency, usage & cost attribution, product engagement, date filters, CSV exports, permissions, integration settings, and support tickets.

## Core Security & Metric Rules
- Tenant resolved server-side from verified `MerchantMembership`; never trust a browser-supplied `X-Merchant-ID` without membership validation (`catalog/operations/router.py` fixed).
- Missing metrics return `null` / `"Unavailable"`, never silently `0`.
- `estimated_cost`, `invoiced_cost`, and `usage_units` are reported separately without hardcoded FX conversion.
- CSV exports are tenant-scoped, allowlist-checked, formula-injection-protected (`safe_csv_cell`), and time-limited.

## Status
`UNIT_TESTED` locally (`INTEGRATION_TESTED` / staging / `merchant-portal` build pending Postgres & `npm install`).
