"""Phase 12.3 — Real usage sessions instrumentation & protocol audit tests.

Verifies documentation completeness, header-only research CSVs, existing pilot
feedback/survey contract enforcement, and G3 threshold preservation.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from fashx.pilot.router import router as pilot_router
from fashx.pilot.schemas import PilotFeedbackRequest, TryonFirst

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = REPO_ROOT / "docs" / "phase-12" / "12.3-real-usage-sessions"
RESEARCH_DIR = REPO_ROOT / "pilot-research"

EXPECTED_DOCS = (
    "README.md",
    "12.3.01-session-research-protocol.md",
    "12.3.02-participant-task-instructions.md",
    "12.3.03-moderator-guidelines.md",
    "12.3.04-observation-framework.md",
    "12.3.05-product-discovery-evaluation.md",
    "12.3.06-photo-upload-evaluation.md",
    "12.3.07-camera-permission-evaluation.md",
    "12.3.08-vto-waiting-evaluation.md",
    "12.3.09-vto-result-rating-framework.md",
    "12.3.10-garment-preservation-evaluation.md",
    "12.3.11-image-quality-complaints.md",
    "12.3.12-fit-expectation-evaluation.md",
    "12.3.13-wardrobe-and-redirect-evaluation.md",
    "12.3.14-technical-incident-procedure.md",
    "12.3.15-participant-feedback-questionnaire.md",
    "12.3.16-privacy-and-evidence-handling.md",
    "12.3.17-test-plan.md",
    "12.3.18-test-execution-report.md",
    "12.3.19-usage-session-report.md",
    "12.3.20-vto-human-quality-report.md",
    "12.3.21-usability-issues-and-prioritization.md",
    "12.3.22-phase-12.3-acceptance-report.md",
)

EXPECTED_CSVS = (
    "session-register.csv",
    "task-observation-register.csv",
    "participant-feedback-register.csv",
    "vto-rating-register.csv",
    "garment-preservation-register.csv",
    "image-quality-complaint-register.csv",
    "fit-expectation-register.csv",
    "technical-incident-register.csv",
    "participant-suggestions-register.csv",
    "daily-session-summary.csv",
)


@pytest.mark.unit
def test_phase12_3_docs_and_header_only_research_csvs_exist() -> None:
    missing_docs = [name for name in EXPECTED_DOCS if not (DOC_DIR / name).is_file()]
    assert missing_docs == [], f"Missing Phase 12.3 docs: {missing_docs}"

    missing_csvs = [name for name in EXPECTED_CSVS if not (RESEARCH_DIR / name).is_file()]
    assert missing_csvs == [], f"Missing pilot-research CSV templates: {missing_csvs}"

    for name in EXPECTED_CSVS:
        lines = [
            line
            for line in (RESEARCH_DIR / name).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(lines) == 1, f"{name} must remain header-only (no PII/fake rows) in git"


@pytest.mark.unit
def test_phase12_3_pilot_feedback_sanitizes_context_and_routes_exist() -> None:
    req = PilotFeedbackRequest(
        kind="privacy",
        message="Unclear disclaimer",
        context={
            "screen": "vto_result",
            "app_version": "1.0.0",
            "job_id": "job-123",
            "raw_photo_url": "https://secret.example.com/photo.jpg",
            "email": "user@example.com",
        },
    )
    assert set(req.context.keys()) == {"screen", "app_version", "job_id"}

    pilot_paths = {getattr(r, "path", "") for r in pilot_router.routes}
    assert "/pilot/feedback" in pilot_paths
    assert "/pilot/surveys/pending" in pilot_paths
    assert "/pilot/survey" in pilot_paths


@pytest.mark.unit
def test_phase12_3_tryon_first_survey_strict_bounds() -> None:
    valid = TryonFirst(looked_like_me=4, trust_for_buying=3, comment="Helpful preview")
    assert valid.looked_like_me == 4

    with pytest.raises(ValidationError):
        TryonFirst(looked_like_me=6, trust_for_buying=3)

    with pytest.raises(ValidationError):
        TryonFirst(looked_like_me=4, trust_for_buying=3, unexpected_field="x")  # type: ignore[call-arg]


@pytest.mark.unit
def test_phase12_3_preserves_g3_realism_gate_threshold() -> None:
    gates_text = (REPO_ROOT / "docs" / "release" / "gates.md").read_text(encoding="utf-8")
    assert "3.5/5.0" in gates_text
