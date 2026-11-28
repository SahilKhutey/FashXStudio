from __future__ import annotations

from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_audit import MerchantAuditEvent

_FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "password",
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "secret",
        "invitation_token",
        "photo",
        "photo_base64",
    }
)


class MerchantAuditAction(StrEnum):
    MERCHANT_CREATED = "MERCHANT_CREATED"
    MERCHANT_APPROVED = "MERCHANT_APPROVED"
    MERCHANT_SUSPENDED = "MERCHANT_SUSPENDED"
    MERCHANT_REACTIVATED = "MERCHANT_REACTIVATED"
    MERCHANT_CLOSED = "MERCHANT_CLOSED"
    MERCHANT_SETTINGS_UPDATED = "MERCHANT_SETTINGS_UPDATED"
    MEMBER_INVITED = "MEMBER_INVITED"
    MEMBER_INVITATION_ACCEPTED = "MEMBER_INVITATION_ACCEPTED"
    MEMBER_INVITATION_REVOKED = "MEMBER_INVITATION_REVOKED"
    MEMBER_ROLE_CHANGED = "MEMBER_ROLE_CHANGED"
    MEMBER_REVOKED = "MEMBER_REVOKED"
    API_KEY_CREATED = "API_KEY_CREATED"
    API_KEY_REVOKED = "API_KEY_REVOKED"
    WIDGET_SESSION_CREATED = "WIDGET_SESSION_CREATED"
    TENANT_ACCESS_DENIED = "TENANT_ACCESS_DENIED"
    CROSS_TENANT_ACCESS_DENIED = "CROSS_TENANT_ACCESS_DENIED"


def sanitize_audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in metadata.items():
        if key.lower() in _FORBIDDEN_METADATA_KEYS:
            continue
        sanitized[key] = value
    return sanitized


async def record_merchant_audit(
    db: AsyncSession,
    *,
    tenant_id: UUID | None,
    actor_user_id: UUID | None,
    actor_type: str,
    action: str,
    resource_type: str,
    resource_id: str | UUID | None,
    outcome: str = "SUCCESS",
    reason_code: str | None = None,
    request_id: str | None = None,
    ip_hash: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> MerchantAuditEvent:
    """Append an immutable merchant audit event inside the caller's transaction."""
    event = MerchantAuditEvent(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        outcome=outcome,
        reason_code=reason_code,
        request_id=request_id,
        ip_hash=ip_hash,
        metadata_json=sanitize_audit_metadata(metadata),
    )
    db.add(event)
    return event
