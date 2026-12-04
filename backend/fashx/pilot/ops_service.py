"""Restricted operator service for Phase 12 pilot definitions, readiness, and live DB summary.

Reads directly from existing PilotParticipant, PilotFeedback, PilotSurveyResponse,
and TryOnJob tables without duplicating analytics or fabricating pilot metrics.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.pilot import PilotFeedback, PilotParticipant, PilotSurveyResponse
from database.models.tryon import TryOnJob
from fashx.pilot.launch_decision import LaunchReviewInputs, evaluate_launch_decision
from fashx.pilot.merchant_value_contracts import PHASE_12_5_SOURCE_MAP
from fashx.pilot.metrics_definitions import PHASE_12_4_METRIC_DEFINITIONS, compute_rate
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
