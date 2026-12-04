"""Phase 12.7 — Formal launch decision evaluator & governance pack audit tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from fashx.pilot.launch_decision import (
    GateVerdict,
    LaunchDecision,
    LaunchReviewInputs,
    SubsystemStatus,
    evaluate_launch_decision,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = REPO_ROOT / "docs" / "phase-12" / "12.7-launch-decision"

EXPECTED_DOCS = (
    "12.7.00-launch-decision-framework.md",
    "12.7.01-technical-readiness-review.md",
    "12.7.02-vto-quality-review.md",
    "12.7.03-user-experience-review.md",
    "12.7.04-merchant-value-review.md",
    "12.7.05-commercial-viability-review.md",
    "12.7.06-security-privacy-review.md",
    "12.7.07-formal-launch-decision.md",
    "12.7.08-next-release-scope.md",
    "12.7.09-public-launch-readiness.md",
    "launch-decision-evidence-register.md",
    "launch-decision-risk-register.md",
    "launch-decision-review-record.md",
    "launch-release-acceptance-criteria.md",
    "launch-decision-approval.md",
)


@pytest.mark.unit
def test_phase12_7_docs_complete_and_current_decision_undecided() -> None:
    missing = [name for name in EXPECTED_DOCS if not (DOC_DIR / name).is_file()]
    assert missing == [], f"Missing Phase 12.7 docs: {missing}"

    decision_doc = (DOC_DIR / "12.7.07-formal-launch-decision.md").read_text(encoding="utf-8")
    assert "FASHX-P12-LD-001" in decision_doc
    assert "UNDECIDED" in decision_doc


@pytest.mark.unit
def test_phase12_7_default_state_is_undecided() -> None:
    assert evaluate_launch_decision(LaunchReviewInputs()) == LaunchDecision.UNDECIDED
    assert SubsystemStatus.LOCAL == "LOCAL"


@pytest.mark.unit
def test_phase12_7_security_or_gate_blocker_prevents_go() -> None:
    # Even if VTO, UX, merchant, and commercial are PASS, security HOLD blocks GO.
    sec_hold = LaunchReviewInputs(
        technical_readiness=GateVerdict.PASS,
        vto_quality=GateVerdict.PASS,
        user_experience=GateVerdict.PASS,
        merchant_value=GateVerdict.PASS,
        commercial_viability=GateVerdict.PASS,
        security_privacy=GateVerdict.HOLD,
        phase11_gates_passed=True,
        authorized_merchants_count=1,
    )
    assert evaluate_launch_decision(sec_hold) != LaunchDecision.GO

    # Critical security blocker forces FIX & RE-RUN, never GO.
    sec_fail = LaunchReviewInputs(
        technical_readiness=GateVerdict.PASS,
        vto_quality=GateVerdict.PASS,
        user_experience=GateVerdict.PASS,
        merchant_value=GateVerdict.PASS,
        commercial_viability=GateVerdict.PASS,
        security_privacy=GateVerdict.PASS,
        phase11_gates_passed=True,
        critical_security_blocker=True,
        authorized_merchants_count=1,
    )
    assert evaluate_launch_decision(sec_fail) == LaunchDecision.FIX_AND_RERUN

    # Missing Phase 11 gates or zero authorized merchants prevents GO.
    no_p11 = LaunchReviewInputs(
        technical_readiness=GateVerdict.PASS,
        vto_quality=GateVerdict.PASS,
        user_experience=GateVerdict.PASS,
        merchant_value=GateVerdict.PASS,
        commercial_viability=GateVerdict.PASS,
        security_privacy=GateVerdict.PASS,
        phase11_gates_passed=False,
        authorized_merchants_count=1,
    )
    assert evaluate_launch_decision(no_p11) == LaunchDecision.UNDECIDED


@pytest.mark.unit
def test_phase12_7_go_pivot_and_stop_decisions() -> None:
    all_pass = LaunchReviewInputs(
        technical_readiness=GateVerdict.PASS,
        vto_quality=GateVerdict.PASS,
        user_experience=GateVerdict.PASS,
        merchant_value=GateVerdict.PASS,
        commercial_viability=GateVerdict.PASS,
        security_privacy=GateVerdict.PASS,
        phase11_gates_passed=True,
        critical_security_blocker=False,
        authorized_merchants_count=1,
    )
    assert evaluate_launch_decision(all_pass) == LaunchDecision.GO

    assert evaluate_launch_decision(LaunchReviewInputs(pivot_recommended=True)) == LaunchDecision.PIVOT
    assert (
        evaluate_launch_decision(LaunchReviewInputs(fundamental_stop_triggered=True))
        == LaunchDecision.STOP
    )
