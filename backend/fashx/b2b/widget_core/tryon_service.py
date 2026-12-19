from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import (
    MerchantStatus,
    Tenant,
    WidgetSession,
    WidgetUploadReservation,
    WidgetUploadStatus,
)
from database.models.tryon import TryOnArtifact, TryOnJob
from fashx.security.errors import forbidden

from .schemas import FitGuidanceResponse, VisualDisclosure


def build_unavailable_fit_guidance(
    reason_code: str = "MISSING_REQUIRED_MEASUREMENT",
) -> FitGuidanceResponse:
    return FitGuidanceResponse(
        status="INSUFFICIENT_DATA",
        recommended_size=None,
        reason_codes=[reason_code],
        explanation=(
            "Fit guidance is not available because the required measurement "
            "information or verified merchant size chart is missing."
        ),
        fit_guaranteed=False,
    )


class WidgetTryOnService:
    """Connects validated widget sessions and uploads to durable VTO job state and signed URLs."""

    def __init__(self, db: AsyncSession, storage: Any, *, signed_url_ttl_s: int = 300) -> None:
        self.db = db
        self.storage = storage
        self.signed_url_ttl_s = signed_url_ttl_s

    async def validate_submission_preconditions(
        self,
        *,
        session: WidgetSession,
        upload_id: UUID,
    ) -> WidgetUploadReservation:
        if session.consent_granted_at is None:
            raise forbidden("CONSENT_REQUIRED")

        if (session.tryon_count or 0) >= 10:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="VTO_RATE_LIMITED",
            )

        upload = (
            await self.db.execute(
                select(WidgetUploadReservation).where(
                    WidgetUploadReservation.id == upload_id,
                    WidgetUploadReservation.session_id == session.id,
                    WidgetUploadReservation.tenant_id == session.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if upload is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="UPLOAD_NOT_FOUND",
            )
        if upload.status != WidgetUploadStatus.VALIDATED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="UPLOAD_INVALID",
            )
        return upload

    async def get_job_for_session(
        self,
        *,
        session: WidgetSession,
        job_id: UUID,
    ) -> TryOnJob:
        if session.tryon_job_id != job_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="TRYON_JOB_NOT_FOUND",
            )
        job = (
            await self.db.execute(select(TryOnJob).where(TryOnJob.id == job_id))
        ).scalar_one_or_none()
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="TRYON_JOB_NOT_FOUND",
            )
        return job

    async def get_signed_result(
        self,
        *,
        session: WidgetSession,
        tenant: Tenant,
        job_id: UUID,
    ) -> dict[str, Any]:
        if tenant.status != MerchantStatus.ACTIVE.value:
            raise forbidden("MERCHANT_SUSPENDED")

        job = await self.get_job_for_session(session=session, job_id=job_id)
        if str(job.status).lower() not in ("completed", "succeeded"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="RESULT_NOT_READY",
            )

        artifact = (
            await self.db.execute(
                select(TryOnArtifact).where(TryOnArtifact.job_id == job.id)
            )
        ).scalar_one_or_none()
        storage_key = (
            getattr(artifact, "result_key", None)
            or getattr(artifact, "artifact_key", None)
            or getattr(artifact, "storage_key", None)
            or getattr(job, "artifact_key", None)
        )
        if not storage_key:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="RESULT_EXPIRED",
            )

        signed_url = self.storage.signed_get_url(storage_key, ttl_s=self.signed_url_ttl_s)
        expires_at = datetime.now(UTC) + timedelta(seconds=self.signed_url_ttl_s)

        return {
            "job_id": str(job.id),
            "status": "completed",
            "result": {
                "asset_id": str(getattr(artifact, "id", job.id)),
                "image_url": signed_url,
                "url_expires_at": expires_at.isoformat(),
            },
            "disclosure": VisualDisclosure().model_dump(),
            "fit_guidance": build_unavailable_fit_guidance().model_dump(),
        }
