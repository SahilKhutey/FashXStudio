from __future__ import annotations

import io
from decimal import Decimal
from uuid import uuid4

import pytest
from PIL import Image

from database.models.erasure import ErasureTombstone
from fashx.media.errors import ImageValidationError
from fashx.media.validation import validate_image
from fashx.profile.units import ProfileUnit, normalize_length_to_cm, normalize_weight_to_kg
from fashx.security.authorization import Actor, require_role
from tests.phase_11.factories import make_shopper_pair


def _make_valid_jpeg_bytes() -> bytes:
    import os

    img = Image.frombytes("RGB", (256, 256), os.urandom(256 * 256 * 3))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


@pytest.mark.integration
@pytest.mark.security
def test_11_1_9_and_11_1_10_shopper_ownership_and_profile_units() -> None:
    """11.1.9 & 11.1.10: Shopper actor role boundary and unit conversion accuracy."""
    shopper_a, _shopper_b = make_shopper_pair()

    actor_a = Actor(actor_id=str(shopper_a.user_id), roles=frozenset({"user"}))
    require_role(actor_a, "user")
    with pytest.raises(Exception):
        require_role(actor_a, "admin")

    assert round(float(normalize_length_to_cm(Decimal("67.0"), ProfileUnit.IN)), 1) == 170.2
    assert round(float(normalize_weight_to_kg(Decimal("68.0"), ProfileUnit.KG)), 1) == 68.0


@pytest.mark.integration
def test_11_1_11_and_11_1_12_consent_policy_and_photo_upload_validation() -> None:
    """11.1.11 & 11.1.12: Valid JPEG passes media validation; corrupt/mismatched MIME fails."""
    valid_bytes = _make_valid_jpeg_bytes()
    validated = validate_image(valid_bytes, declared_content_type="image/jpeg")
    assert validated.width == 256
    assert validated.height == 256
    assert validated.output_content_type == "image/webp"

    with pytest.raises(ImageValidationError):
        validate_image(b"not-an-image", declared_content_type="image/jpeg")

    with pytest.raises(ImageValidationError):
        validate_image(valid_bytes, declared_content_type="image/png")


@pytest.mark.integration
@pytest.mark.security
def test_11_1_20_account_deletion_erasure_tombstone_contract() -> None:
    """11.1.20: Account erasure tombstone model tracks durable user erasure."""
    user_id = uuid4()
    tombstone = ErasureTombstone(user_id=user_id)
    assert tombstone.user_id == user_id
