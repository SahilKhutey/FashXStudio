from __future__ import annotations

from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import TenantDomain
from fashx.security.errors import forbidden


def normalize_origin(origin: str | None, *, require_https: bool = True) -> tuple[str, str]:
    """Normalize and validate an HTTP/HTTPS Origin header without wildcards or ports."""
    if not origin or not origin.strip():
        raise forbidden("ORIGIN_NOT_ALLOWED")

    parsed = urlsplit(origin.strip())
    scheme = parsed.scheme.lower()
    if require_https and scheme != "https":
        raise forbidden("ORIGIN_NOT_ALLOWED")
    if not require_https and scheme not in ("http", "https"):
        raise forbidden("ORIGIN_NOT_ALLOWED")

    if not parsed.hostname or parsed.username or parsed.password:
        raise forbidden("ORIGIN_NOT_ALLOWED")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise forbidden("ORIGIN_NOT_ALLOWED")
    if parsed.port not in (None, 443) and (require_https or parsed.port != 80):
        raise forbidden("ORIGIN_NOT_ALLOWED")

    host = parsed.hostname.encode("idna").decode("ascii").lower().rstrip(".")
    return scheme, host


async def verify_tenant_origin(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    origin: str | None,
    allowed_origins: list[str] | None = None,
    require_https: bool = True,
) -> str:
    """Verify request Origin against verified TenantDomain records and widget allowlist."""
    scheme, host = normalize_origin(origin, require_https=require_https)
    normalized = f"{scheme}://{host}"

    verified_domains = (
        await db.execute(
            select(TenantDomain.domain).where(
                TenantDomain.tenant_id == tenant_id,
                TenantDomain.is_verified.is_(True),
            )
        )
    ).scalars().all()
    if not verified_domains:
        raise forbidden("ORIGIN_NOT_ALLOWED")

    allowed_hosts = {d.strip().lower().rstrip(".") for d in verified_domains if d.strip()}
    if host not in allowed_hosts:
        raise forbidden("ORIGIN_NOT_ALLOWED")

    if allowed_origins:
        explicit = {o.strip().lower().rstrip("/") for o in allowed_origins if o.strip()}
        if normalized not in explicit:
            raise forbidden("ORIGIN_NOT_ALLOWED")

    return normalized
