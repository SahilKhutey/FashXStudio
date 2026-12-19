"""Phase 13.17 regression test for EXIF normalization warning in ImageInspector."""

from __future__ import annotations

import io
import logging
from unittest.mock import patch

from PIL import Image

from fashx.tryon.validation.image_inspector import ImageInspector


def _valid_jpeg() -> bytes:
    img = Image.new("RGB", (600, 800), (100, 140, 180))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_image_inspector_logs_warning_when_exif_transpose_fails(caplog) -> None:
    inspector = ImageInspector()
    with (
        caplog.at_level(logging.WARNING),
        patch(
            "fashx.tryon.validation.image_inspector.ImageOps.exif_transpose",
            side_effect=RuntimeError("bad exif tag"),
        ),
    ):
        result = inspector.inspect(_valid_jpeg())

    assert result.width == 600
    assert result.height == 800
    assert any("EXIF orientation normalization" in rec.message for rec in caplog.records)
