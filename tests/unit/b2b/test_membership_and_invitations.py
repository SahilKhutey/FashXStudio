from __future__ import annotations

from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.merchant_audit import MerchantAuditEvent
from database.models.tenant import (
    InvitationStatus,
    MembershipStatus,
    MerchantInvitation,
    MerchantRole,
    TenantMember,
)
from fashx.b2b.audit.service import sanitize_audit_metadata
from fashx.b2b.auth.permissions import MerchantRoleName
from fashx.b2b.members.invitations import InvitationService, hash_invitation_token
from fashx.b2b.members.service import MembershipService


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

    def scalar_one(self) -> Any:
        return self._value


class _FakeMemberDB:
    def __init__(self, responses: list[Any]) -> None:
        self._responses = list(responses)
        self.added: list[Any] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> _ScalarResult:
        return _ScalarResult(self._responses.pop(0))


def test_audit_metadata_sanitization_strips_secrets() -> None:
    cleaned = sanitize_audit_metadata(
        {
            "role": "ADMIN",
            "token": "raw-secret-token",
            "api_key": "fx_live_123",
            "password": "hunter2",
            "photo_base64": "abc",
        }
    )
    assert cleaned == {"role": "ADMIN"}


def test_invitation_prevents_role_escalation_and_email_mismatch() -> None:
    tenant_id = uuid4()
    inviter_id = uuid4()
    db = _FakeMemberDB([])
    svc = InvitationService(db)  # type: ignore[arg-type]

    # ADMIN cannot invite an OWNER
    with pytest.raises(HTTPException) as exc:
        _run(
            svc.create_invitation(
                tenant_id=tenant_id,
                email="user@example.com",
                role_name=MerchantRoleName.OWNER,
                invited_by=inviter_id,
                inviter_role=MerchantRoleName.ADMIN,
            )
        )
    assert exc.value.status_code == 403

    # Expired invitation is rejected
    role_id = uuid4()
    expired_inv = MerchantInvitation(
        id=uuid4(),
        tenant_id=tenant_id,
        email_normalized="invitee@example.com",
        role_id=role_id,
        token_hash=hash_invitation_token("tok-expired-123456"),
        status=InvitationStatus.PENDING.value,
        invited_by=inviter_id,
        expires_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    exp_db = _FakeMemberDB([expired_inv])
    with pytest.raises(HTTPException) as exp_exc:
        _run(
            InvitationService(exp_db).accept_invitation(  # type: ignore[arg-type]
                raw_token="tok-expired-123456",
                user_id=uuid4(),
                verified_email="invitee@example.com",
            )
        )
    assert exp_exc.value.status_code == 409
    assert exp_exc.value.detail == "INVITATION_EXPIRED"

    # Email mismatch is rejected
    valid_inv = MerchantInvitation(
        id=uuid4(),
        tenant_id=tenant_id,
        email_normalized="invitee@example.com",
        role_id=role_id,
        token_hash=hash_invitation_token("tok-valid-123456"),
        status=InvitationStatus.PENDING.value,
        invited_by=inviter_id,
        expires_at=datetime.now(UTC) + timedelta(hours=24),
    )
    mismatch_db = _FakeMemberDB([valid_inv])
    with pytest.raises(HTTPException) as mis_exc:
        _run(
            InvitationService(mismatch_db).accept_invitation(  # type: ignore[arg-type]
                raw_token="tok-valid-123456",
                user_id=uuid4(),
                verified_email="other@example.com",
            )
        )
    assert mis_exc.value.status_code == 403
    assert mis_exc.value.detail == "INVITATION_EMAIL_MISMATCH"

    # Valid acceptance creates active membership and audit event
    role = MerchantRole(id=role_id, name=MerchantRoleName.CATALOG_MANAGER)
    ok_db = _FakeMemberDB([valid_inv, role, None])
    member = _run(
        InvitationService(ok_db).accept_invitation(  # type: ignore[arg-type]
            raw_token="tok-valid-123456",
            user_id=uuid4(),
            verified_email="Invitee@Example.com",
        )
    )
    assert member.status == MembershipStatus.ACTIVE.value
    assert member.role == MerchantRoleName.CATALOG_MANAGER
    assert valid_inv.status == InvitationStatus.ACCEPTED.value
    assert any(isinstance(x, MerchantAuditEvent) for x in ok_db.added)


def test_last_active_owner_cannot_be_demoted_or_revoked() -> None:
    tenant_id = uuid4()
    owner_member = TenantMember(
        id=uuid4(),
        tenant_id=tenant_id,
        user_id=uuid4(),
        role=MerchantRoleName.OWNER,
        status=MembershipStatus.ACTIVE.value,
    )
    db_demote = _FakeMemberDB([owner_member, 1])
    with pytest.raises(HTTPException) as demote_exc:
        _run(
            MembershipService(db_demote).update_member_role(  # type: ignore[arg-type]
                tenant_id=tenant_id,
                membership_id=owner_member.id,
                new_role_name=MerchantRoleName.ADMIN,
                actor_id=owner_member.user_id,
                actor_role=MerchantRoleName.OWNER,
            )
        )
    assert demote_exc.value.status_code == 409
    assert demote_exc.value.detail == "LAST_OWNER_CANNOT_BE_DEMOTED"

    db_revoke = _FakeMemberDB([owner_member, 1])
    with pytest.raises(HTTPException) as revoke_exc:
        _run(
            MembershipService(db_revoke).revoke_membership(  # type: ignore[arg-type]
                tenant_id=tenant_id,
                membership_id=owner_member.id,
                actor_id=owner_member.user_id,
                actor_role=MerchantRoleName.OWNER,
            )
        )
    assert revoke_exc.value.status_code == 409
    assert revoke_exc.value.detail == "LAST_OWNER_CANNOT_BE_REVOKED"
