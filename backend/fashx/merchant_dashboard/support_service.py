from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_dashboard import MerchantSupportTicket, SupportTicketStatus

from .schemas import SupportTicketCreate


class MerchantSupportService:
    """Tenant-scoped merchant support ticket creation and listing."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_ticket(
        self,
        *,
        merchant_id: UUID,
        created_by: UUID,
        payload: SupportTicketCreate,
    ) -> MerchantSupportTicket:
        ticket = MerchantSupportTicket(
            merchant_id=merchant_id,
            created_by=created_by,
            category=payload.category,
            severity=payload.severity,
            title=payload.title.strip(),
            description=payload.description.strip(),
            source_id=payload.source_id,
            ingest_run_id=payload.ingest_run_id,
            job_reference=payload.job_reference,
            status=SupportTicketStatus.OPEN.value,
        )
        self.db.add(ticket)
        await self.db.flush()
        return ticket

    async def list_tickets(
        self,
        *,
        merchant_id: UUID,
        limit: int = 50,
    ) -> list[MerchantSupportTicket]:
        bounded_limit = max(1, min(limit, 200))
        stmt = (
            select(MerchantSupportTicket)
            .where(MerchantSupportTicket.merchant_id == merchant_id)
            .order_by(MerchantSupportTicket.created_at.desc())
            .limit(bounded_limit)
        )
        return list((await self.db.execute(stmt)).scalars().all())
