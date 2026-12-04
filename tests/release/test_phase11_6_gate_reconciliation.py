from __future__ import annotations

from fashx.release.validator import validate_release
from scripts.rc13.evaluate_release_gates import (
    GateEvidence,
    GateStatus,
    MarketDecision,
    evaluate_release_gates,
)


def test_combined_gate_validators_fail_closed_on_unmeasured_or_synthetic() -> None:
    """Reconciled G1-G6 gate check requires both numeric thresholds and authentic evidence."""
    unmeasured_manifest = {
        "release": "v0.1.0-pilot",
        "environment": "staging",
        "commit": "91221e9",
        "measured_at": "2026-12-04T00:00:00Z",
        "gates": {
            "G1": {"status": "unknown", "evidence": []},
            "G2": {"status": "unknown", "evidence": []},
            "G3": {"status": "unknown", "evidence": []},
            "G4": {"status": "unknown", "evidence": []},
            "G5": {"status": "unknown", "evidence": []},
            "G6": {"status": "unknown", "evidence": []},
        },
    }
    numeric_errors = validate_release(unmeasured_manifest)
    assert len(numeric_errors) == 6

    auth_result = evaluate_release_gates(
        {
            g: GateEvidence(gate_id=g, status=GateStatus.UNKNOWN)
            for g in ("G1", "G2", "G3", "G4", "G5", "G6")
        }
    )
    assert auth_result.decision == MarketDecision.HOLD
    assert len(auth_result.unknown) == 6


def test_combined_gate_validators_reject_synthetic_even_when_status_pass() -> None:
    """Synthetic evidence must be rejected by evaluate_release_gates even if status='pass'."""
    synthetic_map = {
        g: GateEvidence(
            gate_id=g,
            status=GateStatus.PASS,
            evidence_reference=f"docs/evidence/{g.lower()}.json",
            reviewed_by="Founder",
            reviewed_at="2026-12-04T00:00:00Z",
            is_synthetic=True,
        )
        for g in ("G1", "G2", "G3", "G4", "G5", "G6")
    }
    auth_result = evaluate_release_gates(synthetic_map)
    assert auth_result.decision == MarketDecision.HOLD
    assert len(auth_result.unknown) == 6
