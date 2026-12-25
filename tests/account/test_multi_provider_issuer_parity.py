from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from database.models.account import IdentityAccount
from database.models.auth import AuthIdentity
from fashx.account.router import _provider_for
from fashx.core.database import get_session_factory
from fashx.main import app
from fashx.security.deps import Principal, get_verifier
from fashx.security.tokens import Claims


class _StubSupabaseVerifier:
    def __init__(self, issuer: str, subject: str) -> None:
        self._issuer = issuer
        self._subject = subject

    def verify(self, token: str) -> Claims:
        return Claims(subject=self._subject, issuer=self._issuer)


def test_provider_helper_falls_back_to_cognito_when_issuer_missing() -> None:
    assert _provider_for(Principal(user_id=str(uuid4()), subject="s1", roles=frozenset(["user"]))) == "cognito"
    assert (
        _provider_for(
            Principal(
                user_id=str(uuid4()),
                subject="s2",
                roles=frozenset(["user"]),
                issuer="https://proj.supabase.co/auth/v1",
            )
        )
        == "https://proj.supabase.co/auth/v1"
    )


@pytest.mark.asyncio
async def test_supabase_jwks_issuer_persists_through_account_lifecycle() -> None:
    supa_issuer = "https://proj.supabase.co/auth/v1"
    supa_sub = f"supa-sub-{uuid4()}"
    app.dependency_overrides[get_verifier] = lambda: _StubSupabaseVerifier(
        issuer=supa_issuer,
        subject=supa_sub,
    )
    try:
        with TestClient(app, headers={"Authorization": "Bearer fake-supa-jwt"}) as client:
            prov = client.post(
                "/api/v1/account/provision",
                json={"email": f"{supa_sub}@example.com", "email_verified": True},
            )
            assert prov.status_code == 200
            user_id = prov.json()["user_id"]

            me = client.get("/api/v1/account/me")
            assert me.status_code == 200
            assert me.json()["user_id"] == user_id
            assert me.json()["email_normalized"] == f"{supa_sub}@example.com"

            rev = client.post("/api/v1/account/sessions/revoke-all")
            assert rev.status_code == 200

            del_req = client.post("/api/v1/account/deletion-request", json={})
            assert del_req.status_code == 202

            del_status = client.get("/api/v1/account/deletion-status")
            assert del_status.status_code == 200
            assert del_status.json()["user_id"] == user_id

        session_factory = app.dependency_overrides[get_session_factory]()
        async with session_factory() as session:
            auth_id = await session.scalar(
                select(AuthIdentity).where(
                    AuthIdentity.issuer == supa_issuer,
                    AuthIdentity.subject == supa_sub,
                )
            )
            assert auth_id is not None

            id_acc = await session.scalar(
                select(IdentityAccount).where(
                    IdentityAccount.provider == supa_issuer,
                    IdentityAccount.provider_subject == supa_sub,
                )
            )
            assert id_acc is not None
    finally:
        app.dependency_overrides.pop(get_verifier, None)
