"""Restricted operator service for Phase 12 pilot definitions, readiness, and live DB summary.

Reads directly from existing PilotParticipant, PilotFeedback, PilotSurveyResponse,
and TryOnJob tables without duplicating analytics or fabricating pilot metrics.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.pilot import PilotFeedback, PilotParticipant, PilotSurveyResponse
from database.models.tryon import TryOnJob
from fashx.pilot.analysis_contracts import PilotAnalysisRun, compute_percentile
from fashx.pilot.launch_decision import LaunchReviewInputs, evaluate_launch_decision
from fashx.pilot.merchant_value_contracts import PHASE_12_5_SOURCE_MAP
from fashx.pilot.metrics_definitions import (
    PHASE_12_4_METRIC_DEFINITIONS,
    compute_rate,
    compute_vto_latency_breakdown,
)
from scripts.rc13.evaluate_release_gates import (
    REQUIRED_GATES,
    GateEvidence,
    GateStatus,
    evaluate_release_gates,
)


class PilotOpsService:
    """Operator-only readout over existing pilot, try-on, and governance records."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def get_definitions() -> dict[str, Any]:
        return {
            "shopper_metrics_version": "12.4.v1",
            "merchant_value_version": "12.5.v1",
            "shopper_metrics": {
                key: asdict(defn) for key, defn in PHASE_12_4_METRIC_DEFINITIONS.items()
            },
            "merchant_value_sources": dict(PHASE_12_5_SOURCE_MAP),
        }

    @staticmethod
    def get_readiness() -> dict[str, Any]:
        gate_evidence = {
            gate: GateEvidence(gate_id=gate, status=GateStatus.UNKNOWN)
            for gate in REQUIRED_GATES
        }
        gate_result = evaluate_release_gates(gate_evidence)
        launch_decision = evaluate_launch_decision(LaunchReviewInputs())
        return {
            "release_gates_decision": gate_result.decision.value,
            "unknown_gates": list(gate_result.unknown),
            "launch_decision": launch_decision.value,
            "live_pilot_authorized": False,
        }

    async def get_live_summary(self) -> dict[str, Any]:
        participants_count = int(
            (await self.session.execute(select(func.count()).select_from(PilotParticipant))).scalar()
            or 0
        )
        feedback_count = int(
            (await self.session.execute(select(func.count()).select_from(PilotFeedback))).scalar()
            or 0
        )
        survey_count = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(PilotSurveyResponse)
                )
            ).scalar()
            or 0
        )
        eligible_tryon_jobs = int(
            (
                await self.session.execute(
                    select(func.count())
                    .select_from(TryOnJob)
                    .where(TryOnJob.provider != "mock")
                )
            ).scalar()
            or 0
        )
        completed_tryon_jobs = int(
            (
                await self.session.execute(
                    select(func.count())
                    .select_from(TryOnJob)
                    .where(TryOnJob.provider != "mock", TryOnJob.status == "completed")
                )
            ).scalar()
            or 0
        )
        failed_tryon_jobs = int(
            (
                await self.session.execute(
                    select(func.count())
                    .select_from(TryOnJob)
                    .where(TryOnJob.provider != "mock", TryOnJob.status == "failed")
                )
            ).scalar()
            or 0
        )

        return {
            "participants_enrolled": participants_count,
            "feedback_entries": feedback_count,
            "survey_responses": survey_count,
            "tryon_jobs_eligible_non_mock": eligible_tryon_jobs,
            "tryon_jobs_completed_non_mock": completed_tryon_jobs,
            "tryon_jobs_failed_non_mock": failed_tryon_jobs,
            "vto_completion_rate_pct": compute_rate(completed_tryon_jobs, eligible_tryon_jobs),
            "transaction_data_available": False,
            "live_pilot_authorized": False,
        }

    async def get_analysis_snapshot(self) -> dict[str, Any]:
        """Compute reproducible Phase 12.6 latency percentiles & run metadata."""
        now = datetime.now(UTC)
        rows = (
            await self.session.execute(
                select(
                    TryOnJob.created_at,
                    TryOnJob.provider_submitted_at,
                    TryOnJob.provider_completed_at,
                    TryOnJob.completed_at,
                ).where(TryOnJob.provider != "mock", TryOnJob.status == "completed")
            )
        ).all()

        queue_waits: list[float] = []
        inferences: list[float] = []
        outputs: list[float] = []
        totals: list[float] = []
        excluded_missing_timestamps = 0

        for created_at, sub_at, prov_comp_at, comp_at in rows:
            if created_at is None or comp_at is None or comp_at < created_at:
                excluded_missing_timestamps += 1
                continue
            bd = compute_vto_latency_breakdown(
                created_at=created_at,
                provider_submitted_at=sub_at,
                provider_completed_at=prov_comp_at,
                completed_at=comp_at,
            )
            if bd.queue_wait_seconds is not None and bd.queue_wait_seconds >= 0:
                queue_waits.append(bd.queue_wait_seconds)
            if bd.provider_inference_seconds is not None and bd.provider_inference_seconds >= 0:
                inferences.append(bd.provider_inference_seconds)
            if bd.output_processing_seconds is not None and bd.output_processing_seconds >= 0:
                outputs.append(bd.output_processing_seconds)
            if bd.end_to_end_seconds is not None and bd.end_to_end_seconds >= 0:
                totals.append(bd.end_to_end_seconds)

        run = PilotAnalysisRun(
            analysis_id=f"analysis-{uuid4()}",
            pilot_id="closed-pilot-default",
            started_at=now,
            completed_at=now,
            source_snapshot_id="live-db-readout",
            source_commit_sha="HEAD",
            metric_definition_version="12.4.v1",
            analysis_version="12.6.v1",
            environment="runtime",
            population_filter_version="12.6.v1",
            status="HOLD",
        )

        def _pcts(vals: list[float]) -> dict[str, float | int | None]:
            return {
                "count": len(vals),
                "p50_seconds": compute_percentile(vals, 50),
                "p90_seconds": compute_percentile(vals, 90),
                "p95_seconds": compute_percentile(vals, 95),
            }

        return {
            "run": asdict(run),
            "eligible_completed_jobs": len(totals),
            "excluded_invalid_timestamps": excluded_missing_timestamps,
            "latency_percentiles": {
                "queue_wait": _pcts(queue_waits),
                "provider_inference": _pcts(inferences),
                "output_processing": _pcts(outputs),
                "end_to_end": _pcts(totals),
            },
        }

    async def get_quality_summary(self) -> dict[str, Any]:
        """Compute Phase 12.3/12.4/12.6 human realism & survey summary."""
        rows = (
            await self.session.execute(
                select(PilotSurveyResponse.survey_key, PilotSurveyResponse.answers)
            )
        ).all()

        by_key: dict[str, int] = {"tryon_first": 0, "feed_day5": 0, "end_of_pilot": 0}
        realism_scores: list[int] = []
        trust_scores: list[int] = []
        distribution: dict[str, int] = {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}

        for survey_key, answers in rows:
            if survey_key in by_key:
                by_key[survey_key] += 1
            if survey_key == "tryon_first" and isinstance(answers, dict):
                score = answers.get("looked_like_me")
                trust = answers.get("trust_for_buying")
                if isinstance(score, int) and 1 <= score <= 5:
                    realism_scores.append(score)
                    distribution[str(score)] += 1
                if isinstance(trust, int) and 1 <= trust <= 5:
                    trust_scores.append(trust)

        n_realism = len(realism_scores)
        mean_realism = round(sum(realism_scores) / n_realism, 3) if n_realism > 0 else None
        mean_trust = (
            round(sum(trust_scores) / len(trust_scores), 3) if trust_scores else None
        )
        acceptable_count = sum(1 for s in realism_scores if s >= 3)
        strict_count = sum(1 for s in realism_scores if s >= 4)

        return {
            "g3_threshold": 3.5,
            "g3_met": bool(mean_realism is not None and mean_realism >= 3.5),
            "survey_counts": by_key,
            "tryon_first_realism": {
                "count": n_realism,
                "mean_score": mean_realism,
                "mean_trust_for_buying": mean_trust,
                "acceptable_share_3_to_5_pct": compute_rate(acceptable_count, n_realism),
                "strict_share_4_to_5_pct": compute_rate(strict_count, n_realism),
                "distribution": distribution,
            },
        }
