from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from fashx.core.database import get_db_session
from fashx.core.settings import get_settings

from .errors import forbidden, unauthorized
from .identity import IdentityRepo, SqlIdentityRepo
from .tokens import JWKSVerifier, LocalJWTVerifier, TokenVerifier


@dataclass(frozen=True)
class Principal:
    user_id: str
    subject: str
    roles: frozenset[str]
    issuer: str | None = None

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles


def parse_principal_uuid(principal: Principal) -> UUID:
    """Parse an authenticated principal's user_id as a UUID or fail closed with 401."""
    try:
        return UUID(principal.user_id)
    except (ValueError, TypeError, AttributeError):
        raise unauthorized("Authenticated identity has an invalid user ID")


@lru_cache(maxsize=1)
def get_verifier() -> TokenVerifier:
    settings = get_settings()
    if settings.auth_mode == "local":
        if not settings.auth_jwt_secret:
            raise ValueError("AUTH_JWT_SECRET required in local auth mode")
        return LocalJWTVerifier(
            secret=settings.auth_jwt_secret.get_secret_value(),
            issuer=settings.auth_issuer,
            audience=settings.auth_audience,
        )
    elif settings.auth_mode == "jwks":
        if not settings.auth_jwks_url:
            raise ValueError("AUTH_JWKS_URL required in jwks auth mode")
        return JWKSVerifier(
            jwks_url=settings.auth_jwks_url,
            issuer=settings.auth_issuer,
            audience=settings.auth_audience,
        )
    elif settings.auth_mode == "cognito":
        from .cognito import CognitoTokenVerifier

        return CognitoTokenVerifier(
            jwks_url=settings.cognito_jwks_url,
            issuer=settings.cognito_issuer,
            client_id=settings.cognito_app_client_id,
        )
    else:
        raise ValueError(f"Unsupported auth_mode: {settings.auth_mode}")


async def get_identity_repo(
    db: AsyncSession = Depends(get_db_session),
) -> IdentityRepo:
    return SqlIdentityRepo(db)


async def get_principal(
    request: Request,
    verifier: TokenVerifier = Depends(get_verifier),
    repo: IdentityRepo = Depends(get_identity_repo),
) -> Principal:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise unauthorized("Missing or invalid authorization header")

    token = auth_header[7:].strip()
    if not token:
        raise unauthorized("Token cannot be empty")

    claims = verifier.verify(token)

    session_id = getattr(claims, "session_id", None)
    if session_id:
        settings = get_settings()
        issuer = str(getattr(claims, "issuer", ""))
        is_cognito = settings.auth_mode == "cognito" or "cognito-idp" in issuer or hasattr(claims, "client_id")
        provider = "cognito" if is_cognito else (issuer or "unknown")
        if await repo.is_session_revoked(provider, session_id) or (
            provider != "cognito" and await repo.is_session_revoked("cognito", session_id)
        ):
            raise unauthorized("Session has been revoked")

    identity = await repo.resolve(claims.issuer, claims.subject)
    if identity.disabled:
        raise forbidden("Account is disabled")

    return Principal(
        user_id=identity.user_id,
        subject=claims.subject,
        roles=frozenset([identity.role]),
        issuer=claims.issuer,
    )


async def get_optional_principal(
    request: Request,
    verifier: TokenVerifier = Depends(get_verifier),
    repo: IdentityRepo = Depends(get_identity_repo),
) -> Principal | None:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header[7:].strip()
    if not token:
        return None

    try:
        claims = verifier.verify(token)
        session_id = getattr(claims, "session_id", None)
        if session_id:
            settings = get_settings()
            issuer = str(getattr(claims, "issuer", ""))
            is_cognito = settings.auth_mode == "cognito" or "cognito-idp" in issuer or hasattr(claims, "client_id")
            provider = "cognito" if is_cognito else (issuer or "unknown")
            if await repo.is_session_revoked(provider, session_id) or (
                provider != "cognito" and await repo.is_session_revoked("cognito", session_id)
            ):
                return None

        identity = await repo.resolve(claims.issuer, claims.subject)
        if identity.disabled:
            return None
        return Principal(
            user_id=identity.user_id,
            subject=claims.subject,
            roles=frozenset([identity.role]),
            issuer=claims.issuer,
        )
    except Exception:
        return None


def require_role(role: str) -> Callable[[Principal], Principal]:
    def _dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if role not in principal.roles:
            raise forbidden(f"Role '{role}' required")
        return principal

    _dependency.__name__ = f"require_role_{role}"
    return _dependency


def require_self(
    user_id: str,
    principal: Principal = Depends(get_principal),
) -> Principal:
    if principal.user_id != user_id:
        raise forbidden("Forbidden: user_id mismatch")
    return principal
