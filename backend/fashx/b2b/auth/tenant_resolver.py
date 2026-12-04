from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def set_database_tenant(db: AsyncSession, tenant_id: UUID | None) -> None:
    """Bind the transaction-local Postgres RLS tenant context, or clear it when None."""
    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return
    value = str(tenant_id) if tenant_id is not None else ""
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": value},
    )
