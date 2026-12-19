import inspect
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel

from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.core.database import get_session_factory
from fashx.core.dependencies import get_storage, get_tryon_adapter
from fashx.presentation.claims import get_presentation_policy
from fashx.profile.repositories.profile_repository import ProfileUnitOfWork
from fashx.security.deps import Principal, get_principal, parse_principal_uuid
from fashx.tryon.application.get_job_status import (
    GetTryOnJobStatusUseCase,
)
from fashx.tryon.repositories.tryon_repository import TryOnUnitOfWork
from schemas.common.enums import TryOnFailureReason, TryOnStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tryon", tags=["try-on"])


def get_tryon_uow() -> TryOnUnitOfWork:
    return TryOnUnitOfWork(get_session_factory())


def get_tryon_dispatcher() -> Any:
    from fashx.tryon.ports_dispatch import CeleryTryOnJobDispatcher

    return CeleryTryOnJobDispatcher()


def get_profile_uow() -> ProfileUnitOfWork:
    return ProfileUnitOfWork(get_session_factory())


def get_catalog_uow() -> CatalogUnitOfWork:
    return CatalogUnitOfWork(get_session_factory())


class CreateTryOnJobRequest(BaseModel):
    product_id: UUID | None = None
    garment_id: UUID | None = None
    offer_id: UUID | None = None
    shopper_image_asset_id: UUID | None = None
    photo_id: UUID | None = None
    garment_image_asset_id: UUID | None = None
    user_id: UUID | None = None
    render_config: dict[str, Any] | None = None


class TryOnJobSubmissionResponse(BaseModel):
    job_id: UUID
    status: TryOnStatus
    artifact_key: str
    is_cached: bool
    result_url: str | None = None
    progress_stage: str | None = "waiting_for_worker"
    reused: bool | None = False
    status_url: str | None = None


class TryOnJobStatusResponse(BaseModel):
    job_id: UUID
    garment_id: UUID
    status: TryOnStatus
    artifact_key: str
    result_url: str | None = None
    failure_reason: TryOnFailureReason | None = None
    model_version: str
    pipeline_version: str
    provider: str | None = None
    reference_photo_url: str | None = None
    artifact_id: UUID | None = None
    result_type: str = "VISUAL_TRY_ON"
    is_ai_generated: bool = True
    fit_verified: bool = False
    fit_prediction_id: UUID | None = None
    disclaimer_code: str = "VISUAL_TRYON_NOT_FIT_VERIFICATION"
    presentation: dict[str, Any] | None = None


class TryOnJobListItem(BaseModel):
    job_id: UUID
    garment_id: UUID
    status: TryOnStatus
    artifact_key: str
    result_url: str | None = None
    failure_reason: TryOnFailureReason | None = None
    model_version: str
    pipeline_version: str
    created_at: datetime
    expires_at: datetime | None = None
    provider: str | None = "mock"


class TryOnArtifactResponse(BaseModel):
    artifact_key: str
    result_key: str
    model_version: str
    pipeline_version: str
    photo_version: int
    garment_version: int
    quality_reasons: list[str] = []


@router.post(
    "/jobs",
    response_model=TryOnJobSubmissionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def submit_tryon_job(
    request: CreateTryOnJobRequest,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        description="Unique client idempotency key",
    ),
    tryon_uow: TryOnUnitOfWork = Depends(get_tryon_uow),
    profile_uow: ProfileUnitOfWork = Depends(get_profile_uow),
    catalog_uow: CatalogUnitOfWork = Depends(get_catalog_uow),
    adapter: Any = Depends(get_tryon_adapter),
    dispatcher: Any = Depends(get_tryon_dispatcher),
    principal: Principal = Depends(get_principal),
) -> TryOnJobSubmissionResponse:
    from fashx.core.flags import TRYON_ENABLED, is_flag_enabled

    if not await is_flag_enabled(TRYON_ENABLED):
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Virtual try-on processing is temporarily disabled for maintenance",
        )

    effective_user_id = parse_principal_uuid(principal)
    if request.user_id and str(request.user_id) != principal.user_id:
        from fashx.security.errors import forbidden

        raise forbidden("Forbidden: user_id mismatch")

    product_uuid = request.product_id or request.garment_id
    if product_uuid is None:
        from fashx.core.errors import ValidationError

        raise ValidationError("product_id or garment_id is required", field="product_id")

    shopper_asset_uuid = request.shopper_image_asset_id or request.photo_id
    if shopper_asset_uuid is None:
        # Fall back to user's active portrait photo if neither provided
        async with profile_uow:
            active_photo = await profile_uow.photos.get_active_photo(effective_user_id, "tryon_reference")
            if active_photo is None:
                from fashx.core.errors import ValidationError

                raise ValidationError(
                    "User does not have an active portrait photo uploaded.", field="shopper_image_asset_id"
                )
            shopper_asset_uuid = active_photo.id

    from fashx.tryon.application.accept_job import AcceptTryOnCommand, AcceptTryOnJobUseCase

    use_case = AcceptTryOnJobUseCase(
        tryon_uow=tryon_uow,
        profile_uow=profile_uow,
        catalog_uow=catalog_uow,
        adapter=adapter,
    )
    cmd = AcceptTryOnCommand(
        user_id=effective_user_id,
        product_id=product_uuid,
        offer_id=request.offer_id,
        shopper_asset_id=shopper_asset_uuid,
        garment_asset_id=request.garment_image_asset_id,
        idempotency_key=idempotency_key,
        render_config=request.render_config,
    )
    result = await use_case.execute(cmd)
    if not result.reused and not result.is_cached:
        dispatch_res = dispatcher.dispatch(result.job_id)
        if inspect.isawaitable(dispatch_res):
            dispatch_res = await dispatch_res
        if getattr(dispatch_res, "accepted", False):
            try:
                from sqlalchemy import select

                from database.models.operations import OutboxMessageRecord

                async with tryon_uow:
                    session = getattr(tryon_uow, "session", None)
                    if session is not None:
                        stmt = select(OutboxMessageRecord).where(
                            OutboxMessageRecord.topic == "vto.job.queued",
                            OutboxMessageRecord.published_at.is_(None),
                        )
                        records = (await session.scalars(stmt)).all()
                        published_at = datetime.now(UTC)
                        for rec in records:
                            if (rec.payload or {}).get("job_id") == str(result.job_id):
                                rec.published_at = published_at
                        await tryon_uow.commit()
            except Exception:
                logger.warning(
                    "Failed to mark vto.job.queued outbox record published for job %s",
                    result.job_id,
                    exc_info=True,
                )
    return TryOnJobSubmissionResponse(
        job_id=result.job_id,
        status=TryOnStatus(result.status),
        artifact_key=result.artifact_key,
        is_cached=result.is_cached,
        result_url=result.result_url,
        progress_stage=result.progress_stage,
        reused=result.reused,
        status_url=result.status_url,
    )


def _parse_failure_reason(reason: str | None) -> TryOnFailureReason | None:
    if not reason:
        return None
    try:
        return TryOnFailureReason(reason)
    except ValueError:
        return None


@router.get("/jobs", response_model=list[TryOnJobListItem])
async def list_tryon_jobs(
    limit: int = 50,
    principal: Principal = Depends(get_principal),
    tryon_uow: TryOnUnitOfWork = Depends(get_tryon_uow),
    storage: Any = Depends(get_storage),
) -> list[TryOnJobListItem]:
    """List recent try-on jobs for current user with signed URLs and expires_at."""
    try:
        user_uuid = UUID(principal.user_id)
    except ValueError:
        return []

    items: list[TryOnJobListItem] = []
    async with tryon_uow:
        jobs = await tryon_uow.jobs.list_by_user(user_uuid, limit=limit)
        for j in jobs:
            result_url = None
            expires_at = None
            if j.status == "completed":
                artifact = await tryon_uow.artifacts.get_by_artifact_key(j.artifact_key)
                if artifact:
                    result_url = storage.signed_get_url(artifact.result_key, ttl_s=3600)
                    expires_at = datetime.now(UTC) + timedelta(seconds=3600)
            fail_reason = _parse_failure_reason(j.failure_reason)
            items.append(
                TryOnJobListItem(
                    job_id=j.id,
                    garment_id=j.garment_id,
                    status=TryOnStatus(j.status),
                    artifact_key=j.artifact_key,
                    result_url=result_url,
                    failure_reason=fail_reason,
                    model_version=j.model_version,
                    pipeline_version=j.pipeline_version,
                    created_at=j.created_at,
                    expires_at=expires_at,
                    provider=getattr(j, "provider", None) or "mock",
                )
            )
    return items


@router.get("/jobs/{job_id}", response_model=TryOnJobStatusResponse)
async def get_tryon_job_status(
    job_id: UUID,
    principal: Principal = Depends(get_principal),
    tryon_uow: TryOnUnitOfWork = Depends(get_tryon_uow),
    profile_uow: ProfileUnitOfWork = Depends(get_profile_uow),
    storage: Any = Depends(get_storage),
) -> TryOnJobStatusResponse:
    """Retrieve asynchronous try-on job status and artifact URL."""
    use_case = GetTryOnJobStatusUseCase(tryon_uow=tryon_uow, profile_uow=profile_uow)
    res = await use_case.execute(job_id, user_id=principal.user_id)
    fail_reason = _parse_failure_reason(res.failure_reason)
    result_url = None
    if res.result_url:
        result_url = storage.signed_get_url(res.result_url, ttl_s=300)

    reference_photo_url = None
    if getattr(res, "reference_photo_key", None):
        reference_photo_url = storage.signed_get_url(res.reference_photo_key, ttl_s=300)

    return TryOnJobStatusResponse(
        job_id=res.job_id,
        garment_id=res.garment_id,
        status=TryOnStatus(res.status),
        artifact_key=res.artifact_key,
        result_url=result_url,
        failure_reason=fail_reason,
        model_version=res.model_version,
        pipeline_version=res.pipeline_version,
        provider=res.provider,
        reference_photo_url=reference_photo_url,
        artifact_id=res.artifact_id,
        result_type="VISUAL_TRY_ON",
        is_ai_generated=True,
        fit_verified=False,
        fit_prediction_id=None,
        disclaimer_code="VISUAL_TRYON_NOT_FIT_VERIFICATION",
        presentation=get_presentation_policy("VISUAL_TRY_ON")["presentation"],
    )


@router.get("/artifacts/{artifact_key}", response_model=TryOnArtifactResponse)
async def get_tryon_artifact(
    artifact_key: str,
    principal: Principal = Depends(get_principal),
    tryon_uow: TryOnUnitOfWork = Depends(get_tryon_uow),
) -> TryOnArtifactResponse:
    """Retrieve rendered try-on artifact by composite cache key (authenticated and owner-verified)."""
    async with tryon_uow:
        artifact = await tryon_uow.artifacts.get_by_artifact_key(artifact_key)
        if artifact is None:
            from fashx.core.errors import EntityNotFoundError

            raise EntityNotFoundError("TryOnArtifact", artifact_key)

        job = await tryon_uow.jobs.get_by_id(artifact.job_id)
        if job is None:
            from fashx.core.errors import EntityNotFoundError

            raise EntityNotFoundError("TryOnJob", artifact.job_id)

        if str(job.user_id) != principal.user_id:
            from fashx.security.errors import forbidden

            raise forbidden("Forbidden: You cannot access this try-on result")

        return TryOnArtifactResponse(
            artifact_key=artifact.artifact_key,
            result_key=artifact.result_key,
            model_version=artifact.model_version,
            pipeline_version=artifact.pipeline_version,
            photo_version=artifact.photo_version,
            garment_version=artifact.garment_version,
            quality_reasons=artifact.quality_reasons or [],
        )


class TryOnResultUrlResponse(BaseModel):
    job_id: UUID
    result_url: str
    expires_in: int = 3600


@router.post("/jobs/{job_id}/cancel", response_model=TryOnJobStatusResponse)
async def cancel_tryon_job(
    job_id: UUID,
    principal: Principal = Depends(get_principal),
    tryon_uow: TryOnUnitOfWork = Depends(get_tryon_uow),
) -> TryOnJobStatusResponse:
    """Request cancellation of a queued or running try-on job."""
    try:
        user_uuid = UUID(principal.user_id)
    except ValueError:
        from fashx.security.errors import unauthorized

        raise unauthorized("Invalid principal user ID")

    async with tryon_uow:
        job = await tryon_uow.jobs.request_cancel(job_id, user_uuid)
        if job is None:
            from fashx.core.errors import EntityNotFoundError

            raise EntityNotFoundError("TryOnJob", job_id)
        await tryon_uow.commit()

        fail_reason = _parse_failure_reason(job.failure_reason)
        return TryOnJobStatusResponse(
            job_id=job.id,
            garment_id=job.garment_id,
            status=TryOnStatus(job.status),
            artifact_key=job.artifact_key,
            result_url=None,
            failure_reason=fail_reason,
            model_version=job.model_version,
            pipeline_version=job.pipeline_version,
            provider=getattr(job, "provider", None),
        )


@router.get("/jobs/{job_id}/result", response_model=TryOnResultUrlResponse)
async def get_tryon_job_result(
    job_id: UUID,
    principal: Principal = Depends(get_principal),
    tryon_uow: TryOnUnitOfWork = Depends(get_tryon_uow),
    storage: Any = Depends(get_storage),
) -> TryOnResultUrlResponse:
    """Retrieve short-lived authorized signed result URL for a completed try-on job."""
    try:
        user_uuid = UUID(principal.user_id)
    except ValueError:
        from fashx.security.errors import unauthorized

        raise unauthorized("Invalid principal user ID")

    async with tryon_uow:
        job = await tryon_uow.jobs.get_owned(job_id, user_uuid)
        if job is None:
            from fashx.core.errors import EntityNotFoundError

            raise EntityNotFoundError("TryOnJob", job_id)

        if job.status != "completed":
            from fashx.security.errors import ApiError

            raise ApiError(
                409, "job_not_completed", f"Job status is '{job.status}'; result not available."
            )

        artifact = await tryon_uow.artifacts.get_by_artifact_key(job.artifact_key)
        if artifact is None:
            from fashx.core.errors import EntityNotFoundError

            raise EntityNotFoundError("TryOnArtifact", job.artifact_key)

        signed_url = storage.signed_get_url(artifact.result_key, ttl_s=3600)
        return TryOnResultUrlResponse(
            job_id=job.id,
            result_url=signed_url,
            expires_in=3600,
        )


@router.get("/presentation-policy")
async def get_tryon_presentation_policy(
    fit_recommendation_available: bool = False,
) -> dict[str, Any]:
    """Retrieve server-authoritative presentation policy, disclaimers, and copy."""
    return get_presentation_policy(
        result_type="VISUAL_TRY_ON",
        fit_recommendation_available=fit_recommendation_available,
    )

