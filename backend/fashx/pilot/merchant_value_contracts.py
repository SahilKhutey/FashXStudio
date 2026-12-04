"""Phase 12.5 Merchant Value measurement contracts, enums, and calculation guards.

Reuses existing Phase 05 catalog/sync, Phase 07 VTO, and Phase 10 merchant analytics
sources without creating a parallel analytics store.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class ValueEvidenceClassification(StrEnum):
    OBSERVED = "OBSERVED"
    MERCHANT_REPORTED = "MERCHANT_REPORTED"
    ESTIMATED = "ESTIMATED"
    HYPOTHETICAL = "HYPOTHETICAL"


class MerchantContinuationOutcome(StrEnum):
    CONTINUE = "CONTINUE"
    CONTINUE_WITH_CHANGES = "CONTINUE_WITH_CHANGES"
    EXTEND_PILOT = "EXTEND_PILOT"
    PAUSE = "PAUSE"
    STOP = "STOP"
    NO_RESPONSE = "NO_RESPONSE"


class MerchantValueOutcome(StrEnum):
    VALUE_DEMONSTRATED = "VALUE_DEMONSTRATED"
    VALUE_PROMISING = "VALUE_PROMISING"
    VALUE_UNCLEAR = "VALUE_UNCLEAR"
    VALUE_NOT_DEMONSTRATED = "VALUE_NOT_DEMONSTRATED"
    VALUE_NEGATIVE = "VALUE_NEGATIVE"


@dataclass(frozen=True)
class MerchantMetric:
    merchant_id: str
    metric_name: str
    numerator: Decimal | None
    denominator: Decimal | None
    value: Decimal | None
    unit: str
    period_start: datetime
    period_end: datetime
    source_system: str
    definition_version: str = "12.5.v1"
    evidence_classification: ValueEvidenceClassification = ValueEvidenceClassification.OBSERVED
    evidence_reference: str | None = None
    limitation: str | None = None


def calculate_rate(numerator: int, denominator: int) -> Decimal | None:
    """Compute percentage rate; return None on denominator <= 0, reject invalid numerators."""
    if denominator <= 0:
        return None
    if numerator < 0 or numerator > denominator:
        raise ValueError("Invalid metric numerator")
    return ((Decimal(numerator) / Decimal(denominator)) * Decimal("100")).quantize(
        Decimal("0.01")
    )


PHASE_12_5_SOURCE_MAP: dict[str, str] = {
    "12.5.1_onboarding_effort": "catalog_sources + catalog_authorization_evidences + ops_time_log",
    "12.5.2_feed_sync_success": "catalog_sync_runs + catalog_sync_checkpoints",
    "12.5.3_product_coverage": "merchant_products + merchant_offers + catalog_source_permissions",
    "12.5.4_widget_installation": "widget_instances + merchant_event_records",
    "12.5.5_widget_performance": "widget_performance_telemetry",
    "12.5.6_widget_engagement": "merchant_analytics_events (MerchantAnalyticsService)",
    "12.5.7_tryon_starts": "tryon_jobs + merchant_analytics_events",
    "12.5.8_tryon_completions": "tryon_jobs (valid non-mock outputs)",
    "12.5.9_product_redirects": "merchant_analytics_events + create_merchant_redirect",
    "12.5.10_dashboard_usage": "merchant_audit_logs + merchant_sessions",
    "12.5.11_merchant_feedback": "merchant_pilot_feedback",
    "12.5.12_continuation_decision": "merchant_continuation_decisions",
    "12.5.13_willingness_to_pay": "merchant_pricing_feedback",
    "12.5.14_integration_support_cost": "merchant_support_tickets + ops_time_log + provider_billing",
    "12.5.15_value_vs_cost": "consolidated_merchant_value_ledger",
}
