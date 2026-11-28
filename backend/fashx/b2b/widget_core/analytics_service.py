from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import WidgetAnalyticsEvent

_FORBIDDEN_EVENT_KEYS = frozenset(
    {
        "photo",
        "photo_base64",
        "signed_url",
        "image_url",
        "session_token",
        "api_key",
        "token",
        "measurements",
    }
)


def sanitize_event_context(context: dict[str, Any] | None) -> dict[str, Any]:
    if not context:
        return {}
    return {
        k: v
        for k, v in context.items()
        if k.lower() not in _FORBIDDEN_EVENT_KEYS
    }


class WidgetAnalyticsService:
    """Tenant-scoped, privacy-safe widget analytics recorder."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def record_event(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        widget_config_id: UUID | None,
        event_type: str,
        source: str,
        job_id: UUID | None = None,
        context: dict[str, Any] | None = None,
    ) -> WidgetAnalyticsEvent:
        event = WidgetAnalyticsEvent(
            tenant_id=tenant_id,
            session_id=session_id,
            widget_config_id=widget_config_id,
            event_type=event_type,
            source=source,
            job_id=job_id,
            metadata_json=sanitize_event_context(context),
        )
        self.db.add(event)
        return event
