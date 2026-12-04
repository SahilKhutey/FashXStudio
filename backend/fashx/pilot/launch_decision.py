"""Phase 12.7 Fail-Closed Launch Decision Evaluator.

Enforces the Phase 12.7 decision hierarchy:
- Security, privacy, merchant authorization, and Phase 11 release gates are
  non-negotiable mandatory gates (never offset by engagement or VTO scores).
- Current pre-pilot state evaluates strictly to UNDECIDED / HOLD.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class LaunchDecision(StrEnum):
    GO = "GO"
    FIX_AND_RERUN = "FIX & RE-RUN"
    PIVOT = "PIVOT"
    STOP = "STOP"
    UNDECIDED = "UNDECIDED"


class GateVerdict(StrEnum):
    PASS = "PASS"
    HOLD = "HOLD"
    FAIL = "FAIL"
    NA = "NA"


class SubsystemStatus(StrEnum):
    MOCK = "MOCK"
    LOCAL = "LOCAL"
    SANDBOX_VERIFIED = "SANDBOX_VERIFIED"
    PRODUCTION_VERIFIED = "PRODUCTION_VERIFIED"


@dataclass(frozen=True)
class LaunchReviewInputs:
    technical_readiness: GateVerdict = GateVerdict.HOLD
    vto_quality: GateVerdict = GateVerdict.HOLD
    user_experience: GateVerdict = GateVerdict.HOLD
    merchant_value: GateVerdict = GateVerdict.HOLD
    commercial_viability: GateVerdict = GateVerdict.HOLD
    security_privacy: GateVerdict = GateVerdict.HOLD
    phase11_gates_passed: bool = False
    critical_security_blocker: bool = False
    authorized_merchants_count: int = 0
    fundamental_stop_triggered: bool = False
    pivot_recommended: bool = False


def evaluate_launch_decision(inputs: LaunchReviewInputs) -> LaunchDecision:
    """Evaluate formal launch decision with fail-closed mandatory gate safeguards."""
    if inputs.fundamental_stop_triggered:
        return LaunchDecision.STOP

    mandatory_ok = (
        not inputs.critical_security_blocker
        and inputs.security_privacy == GateVerdict.PASS
        and inputs.phase11_gates_passed
        and inputs.authorized_merchants_count >= 1
        and inputs.technical_readiness == GateVerdict.PASS
    )

    if inputs.pivot_recommended and not inputs.critical_security_blocker:
        return LaunchDecision.PIVOT

    all_pillars = (
        inputs.technical_readiness,
        inputs.vto_quality,
        inputs.user_experience,
        inputs.merchant_value,
        inputs.commercial_viability,
        inputs.security_privacy,
    )

    if mandatory_ok and all(verdict == GateVerdict.PASS for verdict in all_pillars):
        return LaunchDecision.GO

    if any(verdict == GateVerdict.FAIL for verdict in all_pillars) or inputs.critical_security_blocker:
        return LaunchDecision.FIX_AND_RERUN

    return LaunchDecision.UNDECIDED
