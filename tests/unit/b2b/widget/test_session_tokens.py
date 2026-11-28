from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.tenant import (
    MerchantStatus,
    Tenant,
    WidgetConfig,
    WidgetConfigStatus,
    WidgetSession,
    WidgetSessionStatus,
)
from fashx.b2b.widget_core.session_service import (
    WidgetSessionService,
    create_session_token,
    hash_token,
)
from fashx.security.errors import ApiError


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, first_val: Any = None, scalar_val: Any = None) -> None:
        self._first = first_val
        self._scalar = scalar_val

    def first(self) -> Any:
        return self._first

    def scalar_one_or_none(self) -> Any:
        return self._scalar


class _FakeSessionDB:
    def __init__(self, responses: list[_Result]) -> None:
        self._responses = list(responses)
        self.added: list[Any] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _Result:
        return self._responses.pop(0)


def test_create_session_token_stores_hash_not_raw_token() -> None:
    raw, hashed = create_session_token()
    assert raw.startswith("wses_")
    assert hashed == hash_token(raw)
    assert raw != hashed

    db = _FakeSessionDB([])
    session, returned_raw = _run(
        WidgetSessionService(db, lifetime_minutes=30).create_session(  # type: ignore[arg-type]
            tenant_id=uuid4(),
            widget_config_id=uuid4(),
            merchant_product_id=uuid4(),
            merchant_offer_id=uuid4(),
            external_product_id="sku-123",
            shopper_ip_hash="iphash",
            origin_domain="https://shop.example.com",
            consent_policy_version="2026.1",
        )
    )
    assert session.token_hash == hash_token(returned_raw)
    assert session.session_token == session.token_hash
    assert session.status == WidgetSessionStatus.ACTIVE.value


def test_resolve_session_blocks_suspended_tenant_disabled_config_and_expiry() -> None:
    raw, hashed = create_session_token()
    tenant = Tenant(
        id=uuid4(),
        slug="shop-a",
        name="Shop A",
        status=MerchantStatus.ACTIVE.value,
    )
    cfg = WidgetConfig(
        id=uuid4(),
        tenant_id=tenant.id,
        public_widget_id="pub_widget_a",
        status=WidgetConfigStatus.DISABLED.value,
    )
    session = WidgetSession(
        id=uuid4(),
        tenant_id=tenant.id,
        widget_config_id=cfg.id,
        session_token=hashed,
        token_hash=hashed,
        shopper_ip_hash="ip",
        external_product_id="sku-1",
        status=WidgetSessionStatus.ACTIVE.value,
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
    )

    db_disabled = _FakeSessionDB(
        [
            _Result(first_val=(session, tenant)),
            _Result(scalar_val=cfg),
        ]
    )
    with pytest.raises(ApiError) as dis_exc:
        _run(WidgetSessionService(db_disabled).resolve_session(raw))  # type: ignore[arg-type]
    assert dis_exc.value.status == 403
    assert dis_exc.value.detail == "WIDGET_DISABLED"

    cfg.status = WidgetConfigStatus.ACTIVE.value
    session.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_expired = _FakeSessionDB(
        [
            _Result(first_val=(session, tenant)),
            _Result(scalar_val=cfg),
        ]
    )
    with pytest.raises(HTTPException) as exp_exc:
        _run(WidgetSessionService(db_expired).resolve_session(raw))  # type: ignore[arg-type]
    assert exp_exc.value.status_code == 401
    assert exp_exc.value.detail == "WIDGET_SESSION_EXPIRED"
