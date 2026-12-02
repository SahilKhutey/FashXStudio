from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

from database.models.merchant_analytics import MerchantAnalyticsEvent
from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.event_writer import insert_merchant_event, validate_event_timestamp
from fashx.analytics.merchant.policy import make_session_pseudonym, validate_event_properties


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, scalar: Any = None) -> None:
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar


class _FakeDB:
    def __init__(self, existing_ids: list[Any]) -> None:
        self._existing = list(existing_ids)
        self.added: list[Any] = []

    def get_bind(self) -> None:
        return None

    def add(self, obj: Any) -> None:
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return _Result(self._existing.pop(0))


def test_event_property_allowlist_and_pii_rejection() -> None:
    ok = validate_event_properties(
        MerchantEventName.WIDGET_IMPRESSION,
        {"placement": "pdp_primary", "widget_version": "2.0.0", "surface": "pdp"},
    )
    assert ok["placement"] == "pdp_primary"

    for bad_props in (
        {"photo_url": "https://cdn.example.com/photo.jpg"},
        {"measurements": {"chest": 92}},
        {"access_token": "secret"},
        {"email": "shopper@example.com"},
        {"arbitrary_unapproved": "value"},
    ):
        with pytest.raises(ValueError):
            validate_event_properties(MerchantEventName.WIDGET_IMPRESSION, bad_props)


def test_timestamp_validation_and_pseudonym_scoping() -> None:
    now = datetime.now(UTC)
    assert validate_event_timestamp(now - timedelta(minutes=2), now=now).tzinfo is not None

    with pytest.raises(ValueError, match="EVENT_TIMESTAMP_MUST_BE_TZ_AWARE"):
        validate_event_timestamp(datetime(2026, 12, 1, 10, 0))
    with pytest.raises(ValueError, match="EVENT_TIMESTAMP_IN_FUTURE"):
        validate_event_timestamp(now + timedelta(minutes=10), now=now)
    with pytest.raises(ValueError, match="EVENT_TIMESTAMP_TOO_OLD"):
        validate_event_timestamp(now - timedelta(days=45), now=now)

    p1 = make_session_pseudonym(b"secret", "tenant-a", "sess-1")
    p2 = make_session_pseudonym(b"secret", "tenant-b", "sess-1")
    assert p1 != p2
    assert len(p1) == 64


def test_insert_merchant_event_deduplicates_duplicate_event_id() -> None:
    tenant_id = uuid4()
    event_id = uuid4()
    now = datetime.now(UTC)

    db_new = _FakeDB([None])
    inserted = _run(
        insert_merchant_event(
            db_new,  # type: ignore[arg-type]
            tenant_id=tenant_id,
            event_id=event_id,
            event_name=MerchantEventName.TRYON_COMPLETED,
            occurred_at=now,
            source=MerchantEventSource.TRYON_LIFECYCLE.value,
            tryon_job_id=uuid4(),
            properties={"duration_ms": 14200, "provider": "fashn_api"},
        )
    )
    assert inserted is True
    assert len(db_new.added) == 1
    assert isinstance(db_new.added[0], MerchantAnalyticsEvent)

    db_dup = _FakeDB([uuid4()])
    deduped = _run(
        insert_merchant_event(
            db_dup,  # type: ignore[arg-type]
            tenant_id=tenant_id,
            event_id=event_id,
            event_name=MerchantEventName.TRYON_COMPLETED,
            occurred_at=now,
            source=MerchantEventSource.TRYON_LIFECYCLE.value,
        )
    )
    assert deduped is False
    assert db_dup.added == []
