from pathlib import Path
from unittest.mock import MagicMock

from fashx.infrastructure.storage.local import LocalStorage
from scripts.staging.validate_storage import validate_storage_operations


def test_storage_operations_round_trip():
    mock_storage = MagicMock()
    mock_storage.get.return_value = b"fashx-staging-validation-payload"
    mock_storage.exists.return_value = False

    outcome = validate_storage_operations(mock_storage)
    assert outcome["overall"] == "PASS"
    steps = {s["step"]: s["status"] for s in outcome["steps"]}
    assert steps["upload"] == "PASS"
    assert steps["download_and_verify"] == "PASS"
    assert steps["delete"] == "PASS"
    assert steps["confirm_deleted"] == "PASS"


def test_storage_operations_delete_not_effective_fails():
    mock_storage = MagicMock()
    mock_storage.get.return_value = b"fashx-staging-validation-payload"
    mock_storage.exists.return_value = True

    outcome = validate_storage_operations(mock_storage)
    assert outcome["overall"] == "FAIL"
    steps = {s["step"]: s["status"] for s in outcome["steps"]}
    assert steps["confirm_deleted"] == "FAIL"


def test_storage_operations_local_storage_round_trip(tmp_path: Path):
    storage = LocalStorage(root_dir=tmp_path)
    outcome = validate_storage_operations(storage)
    assert outcome["overall"] == "PASS"


def test_storage_operations_upload_failure():
    mock_storage = MagicMock()
    mock_storage.put.side_effect = RuntimeError("S3 AccessDenied")

    outcome = validate_storage_operations(mock_storage)
    assert outcome["overall"] == "FAIL"
    assert outcome["steps"][0]["step"] == "upload"
    assert outcome["steps"][0]["status"] == "FAIL"
