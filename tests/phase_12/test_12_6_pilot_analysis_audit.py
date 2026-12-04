"""Phase 12.6 — Pilot analysis contracts, deduplication, and population audit tests."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fashx.pilot.analysis_contracts import (
    PilotAnalysisRun,
    PopulationClass,
    classify_population,
    compute_percentile,
    deduplicate_events,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = REPO_ROOT / "docs" / "phase-12" / "12.6-pilot-analysis"
OUT_DIR = REPO_ROOT / "pilot-analysis-output"

EXPECTED_DOCS = (
    "12.6.00-pilot-analysis-plan.md",
    "12.6.01-data-cleaning-report.md",
    "12.6.02-participant-classification.md",
    "12.6.03-environment-separation.md",
    "12.6.04-activation-analysis.md",
    "12.6.05-vto-success-analysis.md",
    "12.6.06-vto-quality-analysis.md",
    "12.6.07-latency-analysis.md",
    "12.6.08-product-engagement-analysis.md",
    "12.6.09-retention-analysis.md",
    "12.6.10-merchant-engagement-analysis.md",
    "12.6.11-operating-cost-analysis.md",
    "12.6.12-device-failure-analysis.md",
    "12.6.13-garment-category-analysis.md",
    "12.6.14-image-condition-analysis.md",
    "12.6.15-participant-complaint-analysis.md",
    "12.6.16-target-comparison.md",
    "12.6.17-limitations-and-missing-data.md",
    "12.6.18-final-pilot-analysis-report.md",
    "pilot-analysis-metric-dictionary.md",
    "pilot-analysis-methodology.md",
    "pilot-analysis-exclusion-register.md",
    "pilot-analysis-evidence-register.md",
    "pilot-analysis-reproducibility-record.md",
    "pilot-analysis-approval.md",
)

EXPECTED_CSVS = (
    "participant-funnel.csv",
    "vto-outcomes.csv",
    "vto-quality-summary.csv",
    "latency-percentiles.csv",
    "product-engagement.csv",
    "retention-cohorts.csv",
    "merchant-engagement.csv",
    "operating-costs.csv",
    "device-failures.csv",
    "garment-category-failures.csv",
    "image-condition-failures.csv",
    "complaint-summary.csv",
    "target-comparison.csv",
    "missing-data-register.csv",
)


@dataclass(frozen=True)
class _Event:
    event_id: str
    idempotency_key: str | None = None


@pytest.mark.unit
def test_phase12_6_docs_and_header_only_outputs_exist() -> None:
    missing_docs = [name for name in EXPECTED_DOCS if not (DOC_DIR / name).is_file()]
    assert missing_docs == [], f"Missing Phase 12.6 docs: {missing_docs}"

    summary = json.loads((OUT_DIR / "data-quality-summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "NOT_EXECUTED"
    assert summary["real_pilot_events"] == 0

    for name in EXPECTED_CSVS:
        path = OUT_DIR / name
        assert path.is_file(), f"Missing output template: {name}"
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(lines) == 1, f"{name} must remain header-only in git"


@pytest.mark.unit
def test_phase12_6_deduplication_preserves_legitimate_repeats() -> None:
    events = [
        _Event(event_id="e1", idempotency_key="idem-1"),
        _Event(event_id="e1", idempotency_key="idem-1"),  # exact duplicate event_id (PA-001)
        _Event(event_id="e2", idempotency_key="idem-1"),  # retry with same idempotency_key
        _Event(event_id="e3", idempotency_key="idem-2"),  # legitimate repeat action (PA-002)
        _Event(event_id="e4", idempotency_key=None),      # legitimate repeat action without key
    ]
    res = deduplicate_events(events)
    assert res.kept_event_ids == ("e1", "e3", "e4")
    assert res.excluded_event_ids == ("e1", "e2")
    assert res.exclusion_reasons == {
        "e1": "DUPLICATE_EVENT_ID",
        "e2": "DUPLICATE_IDEMPOTENCY_KEY",
    }


@pytest.mark.unit
def test_phase12_6_population_classification_strict() -> None:
    assert (
        classify_population(has_verified_pilot_eligibility=True)
        == PopulationClass.REAL_PILOT
    )
    assert (
        classify_population(is_internal_staff=True, has_verified_pilot_eligibility=True)
        == PopulationClass.INTERNAL_TEST
    )
    assert (
        classify_population(is_designated_test_account=True, has_verified_pilot_eligibility=True)
        == PopulationClass.TEST_ACCOUNT
    )
    assert (
        classify_population(environment="staging", has_verified_pilot_eligibility=True)
        == PopulationClass.STAGING
    )
    assert classify_population(is_synthetic=True) == PopulationClass.SYNTHETIC
    assert classify_population() == PopulationClass.UNKNOWN


@pytest.mark.unit
def test_phase12_6_percentile_and_reproducibility_run() -> None:
    assert compute_percentile([], 95) is None
    durations = [10.0, 12.0, 15.0, 18.0, 30.0]
    assert compute_percentile(durations, 50) == 15.0
    assert compute_percentile(durations, 95) == 27.6

    run = PilotAnalysisRun(
        analysis_id="an-001",
        pilot_id="pilot-001",
        started_at=datetime(2026, 12, 4, 4, 0, 0, tzinfo=UTC),
        completed_at=None,
        source_snapshot_id="snap-pending",
        source_commit_sha="8854a9c",
        metric_definition_version="12.4.v1",
        analysis_version="12.6.v1",
        environment="production",
        population_filter_version="12.6.v1",
        status="HOLD",
    )
    assert run.status == "HOLD"
