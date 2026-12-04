"""Phase 12.5 — Merchant Value source-of-truth & contract audit tests."""
from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from fashx.analytics.merchant.contracts import MerchantEventRecord
from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.service import safe_rate
from fashx.pilot.merchant_value_contracts import (
    PHASE_12_5_SOURCE_MAP,
    MerchantContinuationOutcome,
    MerchantMetric,
    MerchantValueOutcome,
    ValueEvidenceClassification,
    calculate_rate,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = REPO_ROOT / "docs" / "phase-12" / "12.5-merchant-value"

EXPECTED_DOCS = (
    "12.5.00-merchant-value-measurement-plan.md",
    "12.5.01-merchant-onboarding-effort.md",
    "12.5.02-feed-synchronization-report.md",
    "12.5.03-product-coverage-report.md",
    "12.5.04-widget-installation-report.md",
    "12.5.05-widget-performance-report.md",
    "12.5.06-widget-engagement-report.md",
    "12.5.07-tryon-start-report.md",
    "12.5.08-tryon-completion-report.md",
    "12.5.09-merchant-redirect-report.md",
    "12.5.10-dashboard-usage-report.md",
    "12.5.11-merchant-feedback-report.md",
    "12.5.12-continuation-decision.md",
    "12.5.13-willingness-to-pay-report.md",
    "12.5.14-integration-and-support-cost.md",
    "12.5.15-merchant-value-cost-analysis.md",
    "merchant-value-metric-dictionary.md",
    "merchant-value-data-contracts.md",
    "merchant-value-test-plan.md",
    "merchant-value-test-results.md",
    "merchant-value-evidence-register.md",
    "merchant-value-final-assessment.md",
)


@pytest.mark.unit
def test_phase12_5_docs_and_source_map_complete() -> None:
    missing = [name for name in EXPECTED_DOCS if not (DOC_DIR / name).is_file()]
    assert missing == [], f"Missing Phase 12.5 docs: {missing}"
    assert len(PHASE_12_5_SOURCE_MAP) == 15
    assert all(bool(src) for src in PHASE_12_5_SOURCE_MAP.values())


@pytest.mark.unit
def test_phase12_5_calculate_rate_guards() -> None:
    assert calculate_rate(0, 0) is None
    assert calculate_rate(5, 0) is None
    assert calculate_rate(25, 100) == Decimal("25.00")

    with pytest.raises(ValueError, match="Invalid metric numerator"):
        calculate_rate(-1, 10)
    with pytest.raises(ValueError, match="Invalid metric numerator"):
        calculate_rate(11, 10)


@pytest.mark.unit
def test_phase12_5_evidence_and_outcome_classifications() -> None:
    now = datetime(2026, 12, 4, 4, 0, 0, tzinfo=UTC)
    metric = MerchantMetric(
        merchant_id="merchant-001",
        metric_name="sync_success_rate",
        numerator=Decimal("19"),
        denominator=Decimal("20"),
        value=Decimal("95.00"),
        unit="percent",
        period_start=now,
        period_end=now,
        source_system="catalog_sync_runs",
        evidence_classification=ValueEvidenceClassification.OBSERVED,
    )
    assert metric.evidence_classification == ValueEvidenceClassification.OBSERVED
    assert MerchantContinuationOutcome.CONTINUE_WITH_CHANGES == "CONTINUE_WITH_CHANGES"
    assert MerchantValueOutcome.VALUE_UNCLEAR == "VALUE_UNCLEAR"


@pytest.mark.unit
def test_phase12_5_phase10_merchant_analytics_contracts() -> None:
    assert safe_rate(0, 0) is None
    assert safe_rate(3, 4) == 0.75

    ev = MerchantEventRecord(
        event_id=uuid4(),
        event_name=MerchantEventName.WIDGET_IMPRESSION,
        tenant_id=uuid4(),
        occurred_at=datetime.now(UTC),
        source=MerchantEventSource.WIDGET,
    )
    assert ev.schema_version == 1

    with pytest.raises(ValidationError):
        MerchantEventRecord(
            event_id=uuid4(),
            event_name=MerchantEventName.WIDGET_IMPRESSION,
            tenant_id=uuid4(),
            occurred_at=datetime.now(UTC),
            source=MerchantEventSource.WIDGET,
            unexpected="forbidden",  # type: ignore[call-arg]
        )
