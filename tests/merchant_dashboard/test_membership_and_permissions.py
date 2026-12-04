from __future__ import annotations

from collections.abc import Coroutine
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.merchant_dashboard import (
    DashboardMembershipStatus,
    DashboardRole,
    MerchantMembership,
)
from fashx.catalog.operations.router import get_current_merchant_id
from fashx.merchant_dashboard.dependencies import resolve_merchant_context
from fashx.merchant_dashboard.permissions import has_dashboard_permission
from fashx.security.deps import Principal


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, scalar: Any = None, items: list[Any] | None = None) -> None:
        self._scalar = scalar
        self._items = items or []

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[Any]:
        return self._items


class _FakeDB:
    def __init__(self, results: list[_Result]) -> None:
        self._results = list(results)

    async def execute(self, _stmt: Any) -> _Result:
        return self._results.pop(0)


def test_cross_tenant_merchant_selector_is_denied() -> None:
    user_id = uuid4()
    merchant_b = uuid4()

    db = _FakeDB([_Result(scalar=None)])
    with pytest.raises(HTTPException) as exc:
        _run(
            resolve_merchant_context(
                db,  # type: ignore[arg-type]
                user_id=user_id,
                selected_merchant_id=merchant_b,
            )
        )
    assert exc.value.status_code == 403
    assert exc.value.detail == "MERCHANT_ACCESS_DENIED"


def test_catalog_operations_get_current_merchant_id_blocks_unverified_header() -> None:
    user_id = uuid4()
    merchant_b = uuid4()
    principal = Principal(user_id=str(user_id), subject="sub-1", roles=frozenset(["user"]))

    db = _FakeDB([_Result(scalar=None)])
    with pytest.raises(HTTPException) as exc:
        _run(
            get_current_merchant_id(
                x_merchant_id=str(merchant_b),
                principal=principal,
                session=db,  # type: ignore[arg-type]
            )
        )
    assert exc.value.status_code == 403
    assert exc.value.detail == "MERCHANT_ACCESS_DENIED"

    # Valid membership succeeds
    membership = MerchantMembership(
        id=uuid4(),
        merchant_id=merchant_b,
        user_id=user_id,
        role=DashboardRole.CATALOG_MANAGER.value,
        status=DashboardMembershipStatus.ACTIVE.value,
    )
    db_ok = _FakeDB([_Result(scalar=membership)])
    resolved = _run(
        get_current_merchant_id(
            x_merchant_id=str(merchant_b),
            principal=principal,
            session=db_ok,  # type: ignore[arg-type]
        )
    )
    assert resolved == merchant_b


def test_dashboard_role_permission_matrix() -> None:
    assert has_dashboard_permission("ANALYST", "analytics:view")
    assert has_dashboard_permission("ANALYST", "analytics:export")
    assert has_dashboard_permission("ANALYST", "usage:view")
    assert not has_dashboard_permission("ANALYST", "members:manage")
    assert not has_dashboard_permission("ANALYST", "integrations:manage")

    assert has_dashboard_permission("CATALOG_MANAGER", "ingestion:view")
    assert not has_dashboard_permission("CATALOG_MANAGER", "usage:view")
    assert has_dashboard_permission("OWNER", "permissions:manage")
