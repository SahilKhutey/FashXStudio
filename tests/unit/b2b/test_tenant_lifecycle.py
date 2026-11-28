from __future__ import annotations

from collections.abc import Coroutine
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.merchant_audit import MerchantAuditEvent
from database.models.tenant import MerchantStatus, Tenant
from fashx.b2b.audit.service import MerchantAuditAction
from fashx.b2b.tenants.lifecycle import validate_tenant_transition
from fashx.b2b.tenants.service import MerchantTenantService


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _ScalarResult:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one_or_none(self) -> Any:
        return self._value


class _FakeTenantDB:
    def __init__(self, tenant: Tenant | None = None) -> None:
        self.tenant = tenant
        self.added: list[Any] = []
        self.executed: list[Any] = []

    def add(self, obj: Any) -> None:
        self.added.append(obj)
        if isinstance(obj, Tenant):
            if obj.id is None:
                obj.id = uuid4()
            self.tenant = obj

    async def flush(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _ScalarResult:
        self.executed.append(stmt)
        return _ScalarResult(self.tenant)


def test_tenant_lifecycle_transition_matrix() -> None:
    validate_tenant_transition(MerchantStatus.PENDING.value, MerchantStatus.ACTIVE.value)
    validate_tenant_transition(MerchantStatus.ACTIVE.value, MerchantStatus.SUSPENDED.value)
    validate_tenant_transition(MerchantStatus.SUSPENDED.value, MerchantStatus.ACTIVE.value)
    validate_tenant_transition(MerchantStatus.ACTIVE.value, MerchantStatus.CLOSED.value)

    with pytest.raises(ValueError, match="INVALID_TENANT_STATE_TRANSITION"):
        validate_tenant_transition(MerchantStatus.CLOSED.value, MerchantStatus.ACTIVE.value)
    with pytest.raises(ValueError, match="INVALID_TENANT_STATE_TRANSITION"):
        validate_tenant_transition(MerchantStatus.CLOSED.value, MerchantStatus.PENDING.value)


def test_create_approve_suspend_and_close_tenant_records_audit() -> None:
    actor_id = uuid4()
    db = _FakeTenantDB()
    service = MerchantTenantService(db)  # type: ignore[arg-type]

    tenant = _run(
        service.create_pending_tenant(
            slug="Studio-A",
            name="Studio A Apparel",
            actor_id=actor_id,
            request_id="req-1",
        )
    )
    assert tenant.slug == "studio-a"
    assert tenant.status == MerchantStatus.PENDING.value

    _run(service.approve_tenant(tenant_id=tenant.id, actor_id=actor_id, request_id="req-2"))
    assert tenant.status == MerchantStatus.ACTIVE.value

    _run(
        service.suspend_tenant(
            tenant_id=tenant.id,
            actor_id=actor_id,
            reason="Compliance review",
            request_id="req-3",
        )
    )
    assert tenant.status == MerchantStatus.SUSPENDED.value
    assert tenant.suspended_reason == "Compliance review"
    assert len(db.executed) >= 3  # get_tenant + disable TenantKeys + revoke WidgetSessions

    with pytest.raises(HTTPException) as exc_info:
        _run(service.assert_tenant_active(tenant.id))
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == "MERCHANT_SUSPENDED"

    _run(
        service.close_tenant(
            tenant_id=tenant.id,
            actor_id=actor_id,
            reason="Offboarded",
            request_id="req-4",
        )
    )
    assert tenant.status == MerchantStatus.CLOSED.value

    with pytest.raises(HTTPException) as closed_exc:
        _run(service.reactivate_tenant(tenant_id=tenant.id, actor_id=actor_id))
    assert closed_exc.value.status_code == 409

    audit_actions = [
        ev.action for ev in db.added if isinstance(ev, MerchantAuditEvent)
    ]
    assert audit_actions == [
        MerchantAuditAction.MERCHANT_CREATED.value,
        MerchantAuditAction.MERCHANT_APPROVED.value,
        MerchantAuditAction.MERCHANT_SUSPENDED.value,
        MerchantAuditAction.MERCHANT_CLOSED.value,
    ]
