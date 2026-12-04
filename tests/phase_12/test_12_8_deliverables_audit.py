"""Phase 12.8 — Consolidated Phase 12 deliverables & exit-gate audit tests."""
from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PHASE12_DIR = REPO_ROOT / "docs" / "phase-12"
DELIV_DIR = PHASE12_DIR / "12.8-phase-deliverables"

EXPECTED_SUBDIRS = (
    "12.1-pilot-preparation",
    "12.2-shopper-recruitment-activation",
    "12.3-real-usage-sessions",
    "12.4-shopper-experience-measurement",
    "12.5-merchant-value",
    "12.6-pilot-analysis",
    "12.7-launch-decision",
    "12.8-phase-deliverables",
)

EXPECTED_DELIVERABLES = (
    "12.8.00-phase-12-deliverables.md",
    "12.8.01-pilot-participant-report.md",
    "12.8.02-pilot-merchant-report.md",
    "12.8.03-vto-quality-report.md",
    "12.8.04-shopper-experience-report.md",
    "12.8.05-merchant-value-report.md",
    "12.8.06-cost-and-unit-economics-report.md",
    "12.8.07-defect-and-improvement-backlog.md",
    "12.8.08-formal-launch-decision.md",
    "12.8.09-next-release-roadmap.md",
    "phase-12-evidence-register.md",
    "phase-12-acceptance-report.md",
    "phase-12-limitations-register.md",
    "phase-12-approval-record.md",
)


@pytest.mark.unit
def test_phase12_8_all_subphase_directories_and_deliverables_exist() -> None:
    missing_dirs = [name for name in EXPECTED_SUBDIRS if not (PHASE12_DIR / name).is_dir()]
    assert missing_dirs == [], f"Missing Phase 12 directories: {missing_dirs}"

    missing_files = [name for name in EXPECTED_DELIVERABLES if not (DELIV_DIR / name).is_file()]
    assert missing_files == [], f"Missing Phase 12.8 deliverables: {missing_files}"


@pytest.mark.unit
def test_phase12_8_acceptance_and_decision_remain_honestly_unpassed() -> None:
    acceptance = (DELIV_DIR / "phase-12-acceptance-report.md").read_text(encoding="utf-8")
    decision = (DELIV_DIR / "12.8.08-formal-launch-decision.md").read_text(encoding="utf-8")

    assert "NOT YET PASSED" in acceptance
    assert "UNDECIDED" in decision


@pytest.mark.unit
def test_phase12_8_no_fabricated_evidence_in_docs_evidence() -> None:
    evidence_dir = REPO_ROOT / "docs" / "evidence"
    files = sorted(p.name for p in evidence_dir.iterdir() if p.is_file())
    assert files == ["README.md"], f"Unexpected files in docs/evidence/: {files}"
