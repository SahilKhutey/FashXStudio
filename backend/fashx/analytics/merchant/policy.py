from __future__ import annotations

import hashlib
import hmac
from typing import Any

from .enums import MerchantEventName

ALLOWED_PROPERTIES: dict[MerchantEventName, frozenset[str]] = {
    MerchantEventName.WIDGET_IMPRESSION: frozenset(
        {"placement", "widget_version", "surface"}
    ),
    MerchantEventName.PRODUCT_DETAIL_VIEWED: frozenset({"surface", "category"}),
    MerchantEventName.TRYON_STARTED: frozenset({"category", "input_method"}),
    MerchantEventName.TRYON_COMPLETED: frozenset({"duration_ms", "provider", "model_version"}),
    MerchantEventName.TRYON_FAILED: frozenset({"failure_category", "retryable"}),
    MerchantEventName.MERCHANT_REDIRECTED: frozenset({"destination_domain", "redirect_outcome"}),
    MerchantEventName.PRODUCT_SAVED: frozenset({"save_type", "surface", "category"}),
}

PROHIBITED_PROPERTY_KEYS: frozenset[str] = frozenset(
    {
        "photo",
        "photo_url",
        "photo_base64",
        "image_url",
        "signed_url",
        "face_encoding",
        "measurements",
        "height_cm",
        "weight_kg",
        "email",
        "phone",
        "full_name",
        "access_token",
        "api_key",
        "session_token",
        "user_id",
    }
)


def validate_event_properties(
    event_name: MerchantEventName | str,
    properties: dict[str, Any] | None,
) -> dict[str, Any]:
    """Validate event properties against a strict per-event allowlist and PII/secret blocklist."""
    if not properties:
        return {}

    canonical = (
        event_name
        if isinstance(event_name, MerchantEventName)
        else MerchantEventName(event_name)
    )
    allowed = ALLOWED_PROPERTIES[canonical]

    for key in properties:
        if key.lower() in PROHIBITED_PROPERTY_KEYS:
            raise ValueError(f"PROHIBITED_ANALYTICS_PROPERTY:{key}")
        if key not in allowed:
            raise ValueError(f"UNSUPPORTED_ANALYTICS_PROPERTY:{key}")

    return dict(properties)


def make_session_pseudonym(secret: bytes, tenant_id: str, session_id: str) -> str:
    """Create a keyed HMAC-SHA256 tenant-scoped session pseudonym."""
    message = f"{tenant_id}:{session_id}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()
