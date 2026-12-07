"""Unit tests for VTO outbox relay dispatch, immediate submit dispatch, and consent parity."""

from __future__ import annotations

import io
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import select

from database.models.catalog import CanonicalGarment
from database.models.identity import User
from database.models.operations import OutboxMessageRecord
from fashx.api.v1.me import get_profile_uow
from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.catalog.router import get_catalog_uow
from fashx.integration.outbox import SqlOutboxRepository, run_outbox_worker_once
from fashx.main import app
from fashx.profile.repositories.profile_repository import ProfileUnitOfWork
from fashx.tryon.application.process_job import ProcessTryOnJobUseCase
from fashx.tryon.ports_dispatch import DispatchResult
from fashx.tryon.router import get_tryon_dispatcher, get_tryon_uow


def _make_jpeg() -> bytes:
    im = Image.new("RGB", (600, 800), color="blue")
    draw = ImageDraw.Draw(im)
    draw.rectangle([100, 100, 400, 400], fill="white")
    buf = io.BytesIO()
    im.save(buf, format="JPEG")
    return buf.getvalue()


class _RecordingDispatcher:
    def __init__(self, *, accept: bool = True) -> None:
        self.accept = accept
        self.dispatched: list[UUID] = []

    async def dispatch(self, job_id: UUID) -> DispatchResult:
        self.dispatched.append(job_id)
        if not self.accept:
            return DispatchResult(accepted=False, reason="BrokerUnavailable")
        return DispatchResult(accepted=True)


@pytest.mark.asyncio
async def test_outbox_worker_dispatches_vto_job_queued_and_marks_published(
    session_factory,
) -> None:
    job_id = uuid4()
    dispatcher = _RecordingDispatcher(accept=True)

    async with session_factory() as session:
        repo = SqlOutboxRepository(session)
        await repo.add("vto.job.queued", {"job_id": str(job_id), "user_id": str(uuid4())})
        await session.commit()

    async with session_factory() as session:
        processed = await run_outbox_worker_once(
            session,
            storage=SimpleNamespace(),
            tryon_dispatcher=dispatcher,
        )
        await session.commit()

        assert processed == 1
        assert dispatcher.dispatched == [job_id]

        rec = await session.scalar(
            select(OutboxMessageRecord).where(OutboxMessageRecord.topic == "vto.job.queued")
        )
        assert rec is not None
        assert rec.published_at is not None


@pytest.mark.asyncio
async def test_outbox_worker_retains_unpublished_record_when_dispatcher_defers(
    session_factory,
) -> None:
    job_id = uuid4()
    dispatcher = _RecordingDispatcher(accept=False)

    async with session_factory() as session:
        repo = SqlOutboxRepository(session)
        await repo.add("vto.job.queued", {"job_id": str(job_id), "user_id": str(uuid4())})
        await session.commit()

    async with session_factory() as session:
        processed = await run_outbox_worker_once(
            session,
            storage=SimpleNamespace(),
            tryon_dispatcher=dispatcher,
        )
        await session.commit()

        assert processed == 0
        assert dispatcher.dispatched == [job_id]

        rec = await session.scalar(
            select(OutboxMessageRecord).where(OutboxMessageRecord.topic == "vto.job.queued")
        )
        assert rec is not None
        assert rec.published_at is None


@pytest.mark.asyncio
async def test_submit_tryon_job_dispatches_new_job_and_skips_reused() -> None:
    dispatcher = _RecordingDispatcher(accept=True)
    app.dependency_overrides[get_tryon_dispatcher] = lambda: dispatcher

    try:
        client = TestClient(app)
        me_res = client.get("/api/v1/me")
        assert me_res.status_code == 200
        user_id = UUID(me_res.json()["user_id"])

        profile_uow: ProfileUnitOfWork = app.dependency_overrides[get_profile_uow]()
        async with profile_uow:
            existing = await profile_uow.users.get_by_id(user_id)
            if not existing:
                profile_uow.users.add(User(id=user_id))
            await profile_uow.consents.upsert(
                user_id=user_id,
                data_type="THIRD_PARTY_VTO_PROCESSING",
                granted=True,
            )
            photo = await profile_uow.photos.create(
                user_id=user_id,
                photo_type="tryon_reference",
                storage_key=f"u/{user_id}/photos/portrait-dispatch.jpg",
                status="accepted",
                ready_for_tryon=True,
                content_sha256="sha-dispatch-test",
            )
            await profile_uow.commit()

        garment_id = uuid4()
        catalog_uow: CatalogUnitOfWork = app.dependency_overrides[get_catalog_uow]()
        async with catalog_uow:
            catalog_uow.canonical_garments.add(
                CanonicalGarment(
                    id=garment_id,
                    category="tops",
                    subcategory="shirt",
                    gender="unisex",
                    price_minor=199900,
                    active=True,
                    tryon_supported=True,
                    display_name="Dispatch Test Shirt",
                )
            )
            await catalog_uow.commit()

        idemp_key = f"dispatch-idemp-{uuid4()}"
        first = client.post(
            "/api/v1/tryon/jobs",
            json={
                "garment_id": str(garment_id),
                "photo_id": str(photo.id),
            },
            headers={"Idempotency-Key": idemp_key},
        )
        assert first.status_code == 202, first.text
        first_body = first.json()
        job_id = UUID(first_body["job_id"])
        assert first_body["artifact_key"]
        assert dispatcher.dispatched == [job_id]

        # Idempotent replay must reuse the job and NOT re-dispatch
        replay = client.post(
            "/api/v1/tryon/jobs",
            json={
                "garment_id": str(garment_id),
                "photo_id": str(photo.id),
            },
            headers={"Idempotency-Key": idemp_key},
        )
        assert replay.status_code == 202, replay.text
        assert replay.json()["reused"] is True
        assert dispatcher.dispatched == [job_id]

        # Outbox record for the dispatched job should be marked published
        tryon_uow = app.dependency_overrides[get_tryon_uow]()
        async with tryon_uow:
            stmt = select(OutboxMessageRecord).where(
                OutboxMessageRecord.topic == "vto.job.queued",
                OutboxMessageRecord.published_at.is_(None),
            )
            pending = (await tryon_uow.session.scalars(stmt)).all()
            assert not any((r.payload or {}).get("job_id") == str(job_id) for r in pending)
    finally:
        app.dependency_overrides.pop(get_tryon_dispatcher, None)


@pytest.mark.asyncio
async def test_process_job_accepts_third_party_vto_consent_without_body_photo() -> None:
    job_id = uuid4()
    user_id = uuid4()
    garment_id = uuid4()
    job = SimpleNamespace(
        id=job_id,
        user_id=user_id,
        garment_id=garment_id,
        profile_photo_id=uuid4(),
        status="queued",
        artifact_key="art-key-consent",
        request_hash="req-hash-consent",
        provider=None,
        provider_job_id=None,
        cancel_requested=False,
        progress_stage=None,
        attempts=1,
    )

    class _Jobs:
        async def get_by_id(self, jid: object) -> object | None:
            return job if jid == job_id else None

        async def update_status(self, jid: object, status: str, failure_reason: str | None = None) -> object:
            job.status = status
            job.failure_reason = failure_reason
            return job

        async def set_provider_job(self, jid: object, provider: str, prov_id: str) -> object:
            job.provider = provider
            job.provider_job_id = prov_id
            return job

        async def cancel(self, jid: object, reason: str) -> object:
            job.status = "cancelled"
            job.failure_reason = reason
            return job

    class _ProviderAttempts:
        def __init__(self) -> None:
            self.items: list[object] = []

        async def get_by_job_id(self, jid: object) -> list[object]:
            return [a for a in self.items if a.job_id == jid]

        async def create_attempt(self, **kwargs: object) -> object:
            att = SimpleNamespace(id=uuid4(), **kwargs)
            self.items.append(att)
            return att

        async def update_status(self, aid: object, status: str, **kwargs: object) -> object | None:
            return None

    class _Artifacts:
        def __init__(self) -> None:
            self.items: list[object] = []

        def add(self, artifact: object) -> None:
            self.items.append(artifact)

        async def get_by_job_id(self, jid: object) -> object | None:
            return None

    class _TryOnUoW:
        def __init__(self) -> None:
            self.jobs = _Jobs()
            self.provider_attempts = _ProviderAttempts()
            self.artifacts = _Artifacts()
            self.usage = SimpleNamespace(record=self._record)

        async def _record(self, *args: object, **kwargs: object) -> None:
            return None

        async def __aenter__(self) -> _TryOnUoW:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def commit(self) -> None:
            return None

    class _ProfileUoW:
        def __init__(self, *, allow_third_party: bool) -> None:
            self.allow_third_party = allow_third_party
            self.consents = SimpleNamespace(has_consent=self._has_consent)

        async def _has_consent(self, uid: object, purpose: str) -> bool:
            if purpose == "THIRD_PARTY_VTO_PROCESSING":
                return self.allow_third_party
            return False

        async def __aenter__(self) -> _ProfileUoW:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

    class _CatalogUoW:
        def __init__(self) -> None:
            async def _get_garment(gid: object) -> object:
                return SimpleNamespace(id=gid, category="tops", version=1, status="ACTIVE", tryon_supported=True)

            self.canonical_garments = SimpleNamespace(get_by_id=_get_garment)

        async def __aenter__(self) -> _CatalogUoW:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

    class _Storage:
        def __init__(self) -> None:
            self.objects: dict[str, bytes] = {}

        def get(self, key: str) -> bytes:
            return self.objects.get(key, _make_jpeg())

        def put(self, key: str, data: bytes, content_type: str = "image/jpeg") -> None:
            self.objects[key] = data

        def exists(self, key: str) -> bool:
            return key in self.objects

    class _SuccessAdapter:
        provider = "fashn_api"
        model_version = "tryon-v1.6"
        pipeline_version = "v1"

        def submit(self, req: object) -> str:
            return "prov-consent-1"

        def collect(self, pid: str, **kwargs: object) -> object:
            return SimpleNamespace(
                image_bytes=_make_jpeg(),
                latency_ms=800,
                cost_usd_est=0.075,
                model="tryon-v1.6",
                provider="fashn_api",
            )

    valid_jpeg = _make_jpeg()
    res = await ProcessTryOnJobUseCase(
        tryon_uow=_TryOnUoW(),
        profile_uow=_ProfileUoW(allow_third_party=True),
        catalog_uow=_CatalogUoW(),
        adapter=_SuccessAdapter(),
        storage=_Storage(),
    ).execute(job_id, user_photo_bytes=valid_jpeg, garment_image_bytes=valid_jpeg)

    assert res.status == "completed"

    # Without THIRD_PARTY_VTO_PROCESSING or body_photo, job must cancel
    job.status = "queued"
    revoked = await ProcessTryOnJobUseCase(
        tryon_uow=_TryOnUoW(),
        profile_uow=_ProfileUoW(allow_third_party=False),
        catalog_uow=_CatalogUoW(),
        adapter=_SuccessAdapter(),
        storage=_Storage(),
    ).execute(job_id, user_photo_bytes=valid_jpeg, garment_image_bytes=valid_jpeg)

    assert revoked.status == "cancelled"
    assert revoked.failure_reason == "consent_revoked"
