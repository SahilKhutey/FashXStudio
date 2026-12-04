"""Phase 12.6 Pilot Analysis contracts, population classification, and event deduplication.

Reuses Phase 12.4 (`metrics_definitions.py`) and Phase 12.5 (`merchant_value_contracts.py`)
as source-of-truth definitions without duplicating event ingestion.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol


class PopulationClass(StrEnum):
    REAL_PILOT = "REAL_PILOT"
    INTERNAL_TEST = "INTERNAL_TEST"
    TEST_ACCOUNT = "TEST_ACCOUNT"
    SYNTHETIC = "SYNTHETIC"
    STAGING = "STAGING"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class PilotAnalysisRun:
    analysis_id: str
    pilot_id: str
    started_at: datetime
    completed_at: datetime | None
    source_snapshot_id: str
    source_commit_sha: str
    metric_definition_version: str
    analysis_version: str
    environment: str
    population_filter_version: str
    status: str
    report_reference: str | None = None


class CleanableEvent(Protocol):
    event_id: str
    idempotency_key: str | None


@dataclass(frozen=True)
class DeduplicationResult:
    kept_event_ids: tuple[str, ...]
    excluded_event_ids: tuple[str, ...]
    exclusion_reasons: dict[str, str]


def deduplicate_events(events: Iterable[CleanableEvent]) -> DeduplicationResult:
    """Deduplicate retries by (1) immutable event_id, (2) source idempotency_key.

    Preserves legitimate repeat shopper actions that have distinct event_id and
    distinct (or absent) idempotency_key (PA-001, PA-002).
    """
    seen_ids: set[str] = set()
    seen_idem: set[str] = set()
    kept: list[str] = []
    excluded: list[str] = []
    reasons: dict[str, str] = {}

    for ev in events:
        if ev.event_id in seen_ids:
            excluded.append(ev.event_id)
            reasons[ev.event_id] = "DUPLICATE_EVENT_ID"
            continue
        if ev.idempotency_key and ev.idempotency_key in seen_idem:
            excluded.append(ev.event_id)
            reasons[ev.event_id] = "DUPLICATE_IDEMPOTENCY_KEY"
            continue
        seen_ids.add(ev.event_id)
        if ev.idempotency_key:
            seen_idem.add(ev.idempotency_key)
        kept.append(ev.event_id)

    return DeduplicationResult(
        kept_event_ids=tuple(kept),
        excluded_event_ids=tuple(excluded),
        exclusion_reasons=reasons,
    )


def classify_population(
    *,
    is_synthetic: bool = False,
    environment: str = "production",
    is_internal_staff: bool = False,
    is_designated_test_account: bool = False,
    has_verified_pilot_eligibility: bool = False,
) -> PopulationClass:
    """Classify an account/session strictly; REAL_PILOT requires verified eligibility."""
    if is_synthetic:
        return PopulationClass.SYNTHETIC
    if environment.lower() != "production":
        return PopulationClass.STAGING
    if is_internal_staff:
        return PopulationClass.INTERNAL_TEST
    if is_designated_test_account:
        return PopulationClass.TEST_ACCOUNT
    if has_verified_pilot_eligibility:
        return PopulationClass.REAL_PILOT
    return PopulationClass.UNKNOWN


def compute_percentile(values: Sequence[float], percentile: float) -> float | None:
    """Compute percentile from individual durations; return None if empty (PA-013, PA-014)."""
    if not values:
        return None
    if not 0.0 <= percentile <= 100.0:
        raise ValueError("Percentile must be between 0 and 100")
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    rank = (percentile / 100.0) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(ordered[low], 3)
    fraction = rank - low
    interpolated = ordered[low] + (ordered[high] - ordered[low]) * fraction
    return round(interpolated, 3)
