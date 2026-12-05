"""Restricted operator endpoints for Phase 12 pilot governance and live readout."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from fashx.core.database import get_db_session
from fashx.pilot.ops_service import PilotOpsService
from fashx.security.deps import require_role

router = APIRouter(
    prefix="/pilot/admin",
    tags=["pilot-admin"],
    dependencies=[Depends(require_role("admin"))],
)


@router.get("/definitions")
async def get_pilot_metric_definitions() -> dict[str, Any]:
    return PilotOpsService.get_definitions()


@router.get("/readiness")
async def get_pilot_readiness() -> dict[str, Any]:
    return PilotOpsService.get_readiness()


@router.get("/summary")
async def get_pilot_live_summary(
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    return await PilotOpsService(session).get_live_summary()


@router.get("/analysis")
async def get_pilot_analysis_snapshot(
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    return await PilotOpsService(session).get_analysis_snapshot()


@router.get("/quality")
async def get_pilot_quality_summary(
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    return await PilotOpsService(session).get_quality_summary()
