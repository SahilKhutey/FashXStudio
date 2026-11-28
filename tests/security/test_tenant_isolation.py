from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

from database.models.tenant import MerchantStatus, Tenant, TenantKey
from fashx.b2b import widget
from fashx.b2b.auth.dependencies import require_platform_admin
from fashx.b2b.widget import hash_api_key, resolve_authenticated_widget_tenant
from fashx.core.settings import Settings
from fashx.main import create_app
from fashx.security.deps import Principal
from fashx.security.errors import ApiError


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, first_val: Any = None, scalars_val: list[Any] | None = None) -> None:
        self._first = first_val
        self._scalars = scalars_val or []

    def first(self) -> Any:
        return self._first

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[Any]:
        return self._scalars


class _FakeWidgetDB:
    def __init__(self, responses: list[_Result]) -> None:
        self._responses = list(responses)

    async def execute(self, _stmt: Any) -> _Result:
        return self._responses.pop(0)


def test_widget_has_no_hardcoded_demo_keys_or_memory_sessions() -> None:
    assert not hasattr(widget, "_ACTIVE_KEYS")
    assert not hasattr(widget, "_ACTIVE_SESSIONS")


def test_unauthenticated_widget_session_request_fails() -> None:
    db = _FakeWidgetDB([])
    with pytest.raises(ApiError) as exc:
        _run(
            resolve_authenticated_widget_tenant(
                db,  # type: ignore[arg-type]
                raw_api_key=None,
                origin=None,
            )
        )
    assert exc.value.status == 401
    assert "X-FashX-Key" in exc.value.detail


def test_widget_rejects_origin_only_without_api_key() -> None:
    db = _FakeWidgetDB([])
    with pytest.raises(ApiError) as exc:
        _run(
            resolve_authenticated_widget_tenant(
                db,  # type: ignore[arg-type]
                raw_api_key=None,
                origin="https://merchant.example.com",
            )
        )
    assert exc.value.status == 401


def test_widget_rejects_suspended_tenant_and_unverified_origin() -> None:
    raw_key = "fx_live_secret_key_001"
    suspended_tenant = Tenant(
        id=uuid4(),
        slug="suspended-co",
        name="Suspended Co",
        status=MerchantStatus.SUSPENDED.value,
    )
    key_record = TenantKey(
        id=uuid4(),
        tenant_id=suspended_tenant.id,
        key_prefix="fx_live_",
        key_hash=hash_api_key(raw_key),
        is_active=True,
    )
    db_suspended = _FakeWidgetDB([_Result(first_val=(key_record, suspended_tenant))])
    with pytest.raises(ApiError) as sus_exc:
        _run(
            resolve_authenticated_widget_tenant(
                db_suspended,  # type: ignore[arg-type]
                raw_api_key=raw_key,
                origin=None,
            )
        )
    assert sus_exc.value.status == 403
    assert sus_exc.value.detail == "MERCHANT_SUSPENDED"

    active_tenant = Tenant(
        id=uuid4(),
        slug="active-co",
        name="Active Co",
        status=MerchantStatus.ACTIVE.value,
    )
    active_key = TenantKey(
        id=uuid4(),
        tenant_id=active_tenant.id,
        key_prefix="fx_live_",
        key_hash=hash_api_key(raw_key),
        is_active=True,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_origin = _FakeWidgetDB(
        [
            _Result(first_val=(active_key, active_tenant)),
            _Result(scalars_val=["shop.active-co.com"]),
            _Result(scalars_val=["shop.active-co.com"]),
        ]
    )
    with pytest.raises(ApiError) as orig_exc:
        _run(
            resolve_authenticated_widget_tenant(
                db_origin,  # type: ignore[arg-type]
                raw_api_key=raw_key,
                origin="https://evil.example.org",
            )
        )
    assert orig_exc.value.status == 403
    assert orig_exc.value.detail == "ORIGIN_NOT_ALLOWED"


def test_merchant_and_platform_endpoints_are_mounted_and_admin_guarded() -> None:
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/merchant/me" in paths
    assert "/api/v1/merchant/settings" in paths
    assert "/api/v1/merchant/members" in paths
    assert "/api/v1/platform/merchants" in paths
    assert "/api/v1/platform/merchants/{tenant_id}/suspend" in paths

    non_admin = Principal(
        user_id=str(uuid4()),
        subject="sub-1",
        roles=frozenset(["user"]),
    )
    with pytest.raises(ApiError) as exc:
        require_platform_admin(non_admin)
    assert exc.value.status == 403
