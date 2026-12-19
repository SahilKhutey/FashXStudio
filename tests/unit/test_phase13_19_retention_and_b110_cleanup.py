"""Phase 13.19 regression tests for retention wardrobe safety and EXIF None guard."""

from __future__ import annotations

import io
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw

from fashx.application.retention import cleanup_unsaved_tryons
from fashx.profile.images.prepare_photo import PersonPhotoPreparer


def _portrait_jpeg() -> bytes:
    img = Image.new("RGB", (600, 800), (100, 120, 140))
    draw = ImageDraw.Draw(img)
    draw.rectangle([100, 100, 500, 700], fill=(200, 160, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_cleanup_unsaved_tryons_guards_saved_job_siblings_and_deduplicates() -> None:
    job_id = uuid4()
    executed_sql: list[tuple[str, dict]] = []

    async def fake_execute(stmt, params):
        sql_text = str(stmt)
        executed_sql.append((sql_text, params))
        result = MagicMock()
        if "SELECT a.id, a.job_id" in sql_text:
            result.fetchall.return_value = [
                (uuid4(), job_id, "r/1.jpg", "a/1.jpg"),
                (uuid4(), job_id, "r/1.jpg", "a/2.jpg"),
            ]
        else:
            result.rowcount = 1
        return result

    session = SimpleNamespace(execute=AsyncMock(side_effect=fake_execute))
    storage_no_delete = SimpleNamespace()
    res = await cleanup_unsaved_tryons(session, storage=storage_no_delete)

    assert res["storage_keys_purged"] == 0
    assert "NOT EXISTS" in executed_sql[0][0]
    assert executed_sql[1][1]["job_ids"] == [job_id]

    executed_sql.clear()
    storage_with_delete = MagicMock()
    res2 = await cleanup_unsaved_tryons(session, storage=storage_with_delete)
    assert res2["storage_keys_purged"] == 3
    assert storage_with_delete.delete.call_count == 3


def test_person_photo_preparer_handles_none_and_error_from_exif_transpose(caplog) -> None:
    preparer = PersonPhotoPreparer()
    payload = _portrait_jpeg()

    with patch("fashx.profile.images.prepare_photo.ImageOps.exif_transpose", return_value=None):
        prepared = preparer.prepare(payload, run_detector=False)
    assert prepared.width == 600
    assert prepared.height == 800

    with (
        caplog.at_level(logging.WARNING),
        patch(
            "fashx.profile.images.prepare_photo.ImageOps.exif_transpose",
            side_effect=RuntimeError("corrupt exif"),
        ),
    ):
        prepared2 = preparer.prepare(payload, run_detector=False)
    assert prepared2.width == 600
    assert any("EXIF transpose" in rec.message for rec in caplog.records)
