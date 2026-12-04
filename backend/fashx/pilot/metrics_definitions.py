"""Centralized Phase 12.4 Shopper Experience metric definitions and calculation guards.

Maps each pilot metric to existing FashXStudio source-of-truth tables without creating
a parallel analytics store. Enforces zero-denominator safety, latency stage separation,
and cost-per-completed-VTO accounting rules.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class MetricDefinition:
    key: str
    name: str
    numerator: str
    denominator: str
    unit: str
    source: str
    definition_version: str = "12.4.v1"


PHASE_12_4_METRIC_DEFINITIONS: dict[str, MetricDefinition] = {
    "registration_completion": MetricDefinition(
        key="registration_completion",
        name="Registration Completion Rate",
        numerator="completed_pilot_registrations",
        denominator="accepted_pilot_invitations",
        unit="percent",
        source="users + pilot_participants",
    ),
    "onboarding_completion": MetricDefinition(
        key="onboarding_completion",
        name="Onboarding Completion Rate",
        numerator="participants_completing_required_onboarding",
        denominator="participants_completing_registration",
        unit="percent",
        source="onboarding_profiles + user_consents",
    ),
    "time_to_first_product": MetricDefinition(
        key="time_to_first_product",
        name="Time to First Meaningful Product",
        numerator="elapsed_seconds_discovery_start_to_first_pdp",
        denominator="participants_with_first_product_view",
        unit="seconds",
        source="events",
    ),
    "pdp_engagement": MetricDefinition(
        key="pdp_engagement",
        name="Product Detail Engagement Rate",
        numerator="unique_pdp_viewers_with_meaningful_interaction",
        denominator="unique_pdp_viewers",
        unit="percent",
        source="events",
    ),
    "vto_initiation": MetricDefinition(
        key="vto_initiation",
        name="VTO Job Initiation Rate",
        numerator="unique_participants_creating_valid_tryon_job",
        denominator="unique_participants_entering_vto",
        unit="percent",
        source="tryon_jobs + events",
    ),
    "vto_completion": MetricDefinition(
        key="vto_completion",
        name="VTO Job Completion Rate",
        numerator="valid_completed_tryon_jobs_excluding_mock",
        denominator="eligible_submitted_tryon_jobs",
        unit="percent",
        source="tryon_jobs",
    ),
    "vto_failure_rate": MetricDefinition(
        key="vto_failure_rate",
        name="VTO Failure Rate",
        numerator="failed_eligible_tryon_jobs",
        denominator="eligible_submitted_tryon_jobs",
        unit="percent",
        source="tryon_jobs",
    ),
    "vto_inference_latency": MetricDefinition(
        key="vto_inference_latency",
        name="VTO End-to-End & Stage Latency (P50/P90/P95)",
        numerator="stage_durations_seconds",
        denominator="valid_completed_tryon_jobs",
        unit="seconds",
        source="tryon_jobs",
    ),
    "vto_realism_rating": MetricDefinition(
        key="vto_realism_rating",
        name="VTO Realism Rating (1-5)",
        numerator="sum_valid_realism_ratings",
        denominator="valid_realism_ratings_count",
        unit="score_1_5",
        source="pilot_survey_responses + tryon_feedback",
    ),
    "garment_preservation_rating": MetricDefinition(
        key="garment_preservation_rating",
        name="Garment Preservation Rating (1-5)",
        numerator="sum_valid_preservation_ratings",
        denominator="valid_preservation_ratings_count",
        unit="score_1_5",
        source="pilot_survey_responses + tryon_feedback",
    ),
    "saved_look_rate": MetricDefinition(
        key="saved_look_rate",
        name="Saved Look Rate",
        numerator="participants_with_persisted_saved_look",
        denominator="participants_with_successful_vto",
        unit="percent",
        source="saved_looks + tryon_jobs",
    ),
    "merchant_redirect_rate": MetricDefinition(
        key="merchant_redirect_rate",
        name="PDP-to-Merchant Redirect Rate",
        numerator="unique_pdp_viewers_with_authorized_redirect",
        denominator="unique_pdp_viewers",
        unit="percent",
        source="events + merchant_offers",
    ),
    "return_visit_rate": MetricDefinition(
        key="return_visit_rate",
        name="Meaningful Return Visit Rate",
        numerator="participants_with_meaningful_subsequent_session",
        denominator="activated_participants",
        unit="percent",
        source="events",
    ),
    "week_two_retention": MetricDefinition(
        key="week_two_retention",
        name="Day-14 Cohort Retention",
        numerator="eligible_participants_active_in_day14_window",
        denominator="participants_eligible_for_day14_measurement",
        unit="percent",
        source="events + pilot_participants",
    ),
    "support_request_rate": MetricDefinition(
        key="support_request_rate",
        name="Shopper Support Request Rate",
        numerator="participants_submitting_support_request",
        denominator="activated_participants",
        unit="percent",
        source="pilot_feedback + merchant_support_tickets",
    ),
    "cost_per_completed_vto": MetricDefinition(
        key="cost_per_completed_vto",
        name="Cost per Completed VTO",
        numerator="total_actual_provider_and_infra_cost_including_billable_failures",
        denominator="valid_completed_non_mock_vto_jobs",
        unit="currency",
        source="tryon_jobs + provider_billing_ledger",
    ),
}


def compute_rate(numerator: int, denominator: int) -> float | None:
    """Compute percentage rate; return None when denominator <= 0 (MET-028)."""
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100.0, 2)


@dataclass(frozen=True)
class VTOLatencyBreakdown:
    queue_wait_seconds: float | None
    provider_inference_seconds: float | None
    output_processing_seconds: float | None
    end_to_end_seconds: float | None


def compute_vto_latency_breakdown(
    *,
    created_at: datetime,
    provider_submitted_at: datetime | None,
    provider_completed_at: datetime | None,
    completed_at: datetime | None,
) -> VTOLatencyBreakdown:
    """Separate queue wait, provider inference, output processing, and total duration."""
    queue_wait = (
        round((provider_submitted_at - created_at).total_seconds(), 3)
        if provider_submitted_at is not None
        else None
    )
    provider_inf = (
        round((provider_completed_at - provider_submitted_at).total_seconds(), 3)
        if provider_submitted_at is not None and provider_completed_at is not None
        else None
    )
    output_proc = (
        round((completed_at - provider_completed_at).total_seconds(), 3)
        if provider_completed_at is not None and completed_at is not None
        else None
    )
    total = (
        round((completed_at - created_at).total_seconds(), 3)
        if completed_at is not None
        else None
    )
    return VTOLatencyBreakdown(
        queue_wait_seconds=queue_wait,
        provider_inference_seconds=provider_inf,
        output_processing_seconds=output_proc,
        end_to_end_seconds=total,
    )


def compute_cost_per_completed_vto(
    *,
    total_actual_provider_charge: Decimal,
    total_allocated_infra_cost: Decimal,
    valid_completed_jobs: int,
) -> Decimal | None:
    """Compute actual cost per completed VTO; returns None if valid_completed_jobs <= 0.

    Billable failed or duplicate provider attempts must be included in
    `total_actual_provider_charge`; free/mock executions must be excluded from
    `valid_completed_jobs`.
    """
    if valid_completed_jobs <= 0:
        return None
    total = total_actual_provider_charge + total_allocated_infra_cost
    return (total / Decimal(valid_completed_jobs)).quantize(Decimal("0.01"))
