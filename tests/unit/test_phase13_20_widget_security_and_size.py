"""Phase 13.20 verification tests for storefront widget v2 security, hygiene, and size budget."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WIDGET_V2 = REPO_ROOT / "static/widget/v2/fashx-widget.js"
WIDGET_V1 = REPO_ROOT / "static/widget/fashx-widget.js"


def test_widget_v2_bundle_budget_and_invariants() -> None:
    raw = WIDGET_V2.read_bytes()
    assert len(raw) < 45 * 1024, f"widget v2 exceeds 45KB budget: {len(raw)} bytes"

    src = raw.decode("utf-8")
    for forbidden in (
        "House of Indya",
        "house-of-indya",
        "fit_score",
        "X-FashX-Key",
        "/dev-files/",
        "sess_demo_fallback",
        "samplephoto",
    ):
        assert forbidden not in src, f"forbidden string found in widget v2: {forbidden}"

    for required in (
        "function isSafeUrl(",
        "function createIdempotencyKey(",
        "clearError()",
        "data-restart",
        "if (!this.uploadId)",
        "if (this.destroyed) return;",
        "Upload URL is invalid or insecure",
        "Result image URL is invalid or unavailable",
    ):
        assert required in src, f"missing hardening guard in widget v2: {required}"


def test_legacy_widget_v1_removes_fake_fallbacks_and_escapes_html() -> None:
    src = WIDGET_V1.read_text(encoding="utf-8")
    assert "sess_demo_fallback" not in src
    assert "data:image/jpeg;base64,samplephoto" not in src
    assert "data.result_image_url || previewImg.src" not in src
    assert "escapeHtml(" in src
    assert "safeCssColor(" in src
    assert "if (!res.ok)" in src
