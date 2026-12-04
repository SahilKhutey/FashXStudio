"""Phase 12.4 — Shopper experience measurement & source-of-truth audit tests.

Verifies the 25-file docs pack, 17 header-only CSV export templates, centralized
metric definition registry, zero-denominator guards, latency stage separation,
and cost-per-completed-VTO accounting rules.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from fashx.pilot.metrics_definitions import (
    PHASE_12_4_METRIC_DEFINITIONS,
    compute_cost_per_completed_vto,
    compute_rate,
    compute_vto_latency_breakdown,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = REPO_ROOT / "docs" / "phase-12" / "12.4-shopper-experience-measurement"
METRICS_DIR = REPO_ROOT / "pilot-metrics"

EXPECTED_DOCS = (
    "README.md",
    "12.4.01-measurement-architecture.md",
    "12.4.02-event-taxonomy.md",
    "12.4.03-metric-definitions.md",
    "12.4.04-registration-completion-report.md",
    "12.4.05-onboarding-completion-report.md",
    "12.4.06-time-to-first-product-report.md",
    "12.4.07-product-detail-engagement-report.md",
    "12.4.08-vto-initiation-report.md",
    "12.4.09-vto-completion-report.md",
    "12.4.10-vto-failure-analysis-report.md",
    "12.4.11-vto-inference-latency-report.md",
    "12.4.12-vto-realism-rating-report.md",
    "12.4.13-garment-preservation-report.md",
    "12.4.14-saved-look-rate-report.md",
    "12.4.15-merchant-redirect-report.md",
    "12.4.16-return-visit-report.md",
    "12.4.17-week-two-retention-report.md",
    "12.4.18-shopper-support-report.md",
    "12.4.19-cost-per-completed-vto-report.md",
    "12.4.20-dashboard-specification.md",
    "12.4.21-metric-test-plan.md",
    "12.4.22-test-execution-report.md",
    "12.4.23-data-quality-and-limitations.md",
    "12.4.24-phase-12.4-acceptance-report.md",
)

EXPECTED_CSVS = (
    "registration-metrics.csv",
    "onboarding-metrics.csv",
    "discovery-metrics.csv",
    "product-engagement.csv",
    "vto-initiation.csv",
    "vto-completion.csv",
    "vto-failures.csv",
    "vto-latency.csv",
    "vto-realism.csv",
    "garment-preservation.csv",
    "saved-look-metrics.csv",
    "merchant-redirect-metrics.csv",
    "return-visits.csv",
    "retention-cohorts.csv",
    "support-metrics.csv",
    "provider-cost-ledger-export.csv",
    "shopper-experience-summary.csv",
)


@pytest.mark.unit
def test_phase12_4_docs_and_header_only_metric_csvs_exist() -> None:
    missing_docs = [name for name in EXPECTED_DOCS if not (DOC_DIR / name).is_file()]
    assert missing_docs == [], f"Missing Phase 12.4 docs: {missing_docs}"

    missing_csvs = [name for name in EXPECTED_CSVS if not (METRICS_DIR / name).is_file()]
    assert missing_csvs == [], f"Missing pilot-metrics CSV templates: {missing_csvs}"

    for name in EXPECTED_CSVS:
        lines = [
            line
            for line in (METRICS_DIR / name).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(lines) == 1, f"{name} must remain header-only in git"


@pytest.mark.unit
def test_phase12_4_metric_registry_complete() -> None:
    assert len(PHASE_12_4_METRIC_DEFINITIONS) == 16
    for key, metric in PHASE_12_4_METRIC_DEFINITIONS.items():
        assert metric.key == key
        assert metric.numerator
        assert metric.denominator
        assert metric.source
        assert metric.definition_version == "12.4.v1"


@pytest.mark.unit
def test_phase12_4_zero_denominator_guard() -> None:
    assert compute_rate(0, 0) is None
    assert compute_rate(5, 0) is None
    assert compute_rate(32, 40) == 80.0


@pytest.mark.unit
def test_phase12_4_vto_latency_stage_separation() -> None:
    t0 = datetime(2026, 12, 4, 4, 0, 0, tzinfo=UTC)
    t3 = t0 + timedelta(seconds=2.5)
    t4 = t3 + timedelta(seconds=14.0)
    t7 = t4 + timedelta(seconds=1.5)

    breakdown = compute_vto_latency_breakdown(
        created_at=t0,
        provider_submitted_at=t3,
        provider_completed_at=t4,
        completed_at=t7,
    )
    assert breakdown.queue_wait_seconds == 2.5
    assert breakdown.provider_inference_seconds == 14.0
    assert breakdown.output_processing_seconds == 1.5
    assert breakdown.end_to_end_seconds == 18.0


@pytest.mark.unit
def test_phase12_4_cost_per_completed_vto_accounting() -> None:
    assert (
        compute_cost_per_completed_vto(
            total_actual_provider_charge=Decimal("3000.00"),
            total_allocated_infra_cost=Decimal("3000.00"),
            valid_completed_jobs=0,
        )
        is None
    )
    # Includes failed/duplicate billable provider charges in numerator; valid jobs only in denominator.
    cost = compute_cost_per_completed_vto(
        total_actual_provider_charge=Decimal("3000.00"),
        total_allocated_infra_cost=Decimal("3000.00"),
        valid_completed_jobs=400,
    )
    assert cost == Decimal("15.00")
