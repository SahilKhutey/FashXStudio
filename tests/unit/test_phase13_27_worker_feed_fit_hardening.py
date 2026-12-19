"""Phase 13.27 unit tests: worker adapter cleanup, job terminal/submit guards, feed honesty, ranker bounds, fit basis handling."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import ValidationError

from fashx.application.ports.tryon import TryOnError
from fashx.catalog.size_charts.schemas import (
    MeasurementBasis,
    MeasurementUnit,
    MerchantSizeChartResponse,
    SizeChartRow,
    SizeChartStatus,
)
from fashx.fit.contracts import FitOutcome, FitProductInput, ShopperMeasurementsInput
from fashx.fit.service import FitRecommendationService, _size_ranges_from_chart
from fashx.recommendation.application.generate_feed import (
    GenerateFeedCommand,
    GenerateFeedUseCase,
)
from fashx.recommendation.compatibility import CompatibilityScore
from fashx.recommendation.filters import CandidateItem
from fashx.recommendation.ranker import PersonalizedRanker, ScoredItem
from fashx.tryon.application.process_job import ProcessTryOnJobUseCase
from fashx.workers import app as worker_app


def _make_jpeg() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), (120, 140, 160)).save(buf, format="JPEG")
    return buf.getvalue()


class _FakeJobsRepo:
    def __init__(self, job: SimpleNamespace) -> None:
        self.job = job
        self.updated: list[tuple[str, str | None]] = []
        self.failed: list[tuple[str, str]] = []

    async def get_by_id(self, _job_id: object) -> SimpleNamespace:
        return self.job

    async def update_status(
        self, _job_id: object, status: str, failure_reason: str | None = None
    ) -> None:
        self.job.status = status
        self.job.failure_reason = failure_reason
        self.updated.append((status, failure_reason))

    async def fail(self, _job_id: object, code: str, msg: str) -> None:
        self.job.status = "failed"
        self.job.failure_reason = code
        self.failed.append((code, msg))


class _FakeAttemptsRepo:
    def __init__(self) -> None:
        self.records: list[SimpleNamespace] = []

    async def get_by_job_id(self, _job_id: object) -> list[SimpleNamespace]:
        return list(self.records)

    async def create_attempt(self, **kwargs: object) -> SimpleNamespace:
        rec = SimpleNamespace(id=uuid4(), **kwargs)
        self.records.append(rec)
        return rec

    async def update_status(self, attempt_id: object, **kwargs: object) -> None:
        for rec in self.records:
            if rec.id == attempt_id:
                for key, val in kwargs.items():
                    setattr(rec, key, val)


class _FakeUoW:
    def __init__(self, **attrs: object) -> None:
        for k, v in attrs.items():
            setattr(self, k, v)

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def commit(self) -> None:
        return None


def _make_tryon_deps(job: SimpleNamespace) -> tuple[_FakeUoW, _FakeUoW, _FakeUoW]:
    jobs = _FakeJobsRepo(job)
    attempts = _FakeAttemptsRepo()
    tryon_uow = _FakeUoW(jobs=jobs, provider_attempts=attempts)
    consents = SimpleNamespace(has_consent=AsyncMock(return_value=True))
    profile_uow = _FakeUoW(consents=consents)
    garment = SimpleNamespace(id=job.garment_id, category="tops")
    canonical = SimpleNamespace(get_by_id=AsyncMock(return_value=garment))
    catalog_uow = _FakeUoW(canonical_garments=canonical)
    return tryon_uow, profile_uow, catalog_uow


def test_run_tryon_job_closes_adapter_on_error() -> None:
    job_id = uuid4()
    fake_adapter = MagicMock()
    fake_adapter.close = MagicMock()

    with (
        patch.object(worker_app, "get_session_factory", return_value=MagicMock()),
        patch.object(worker_app, "get_storage", return_value=MagicMock()),
        patch("fashx.core.dependencies.get_tryon_adapter", return_value=fake_adapter),
        patch(
            "fashx.tryon.application.process_job.ProcessTryOnJobUseCase.execute",
            new=AsyncMock(side_effect=RuntimeError("boom")),
        ),
    ):
        with pytest.raises(RuntimeError, match="boom"):
            worker_app.run_tryon_job(job_id)

    fake_adapter.close.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["cancelled", "failed", "submission_unknown"])
async def test_process_job_skips_terminal_and_ambiguous_states(status: str) -> None:
    job = SimpleNamespace(
        id=uuid4(),
        user_id=uuid4(),
        garment_id=uuid4(),
        status=status,
        artifact_key="k",
        failure_reason="prior_reason",
    )
    tryon_uow, profile_uow, catalog_uow = _make_tryon_deps(job)
    adapter = MagicMock()
    use_case = ProcessTryOnJobUseCase(
        tryon_uow=tryon_uow,  # type: ignore[arg-type]
        profile_uow=profile_uow,  # type: ignore[arg-type]
        catalog_uow=catalog_uow,  # type: ignore[arg-type]
        adapter=adapter,
        storage=MagicMock(),
    )

    res = await use_case.execute(job.id)
    assert res.status == status
    assert res.failure_reason == "prior_reason"
    assert job.status == status
    assert not tryon_uow.jobs.updated  # type: ignore[attr-defined]
    adapter.submit.assert_not_called()


@pytest.mark.asyncio
async def test_process_job_fails_non_retryable_submit_error_instead_of_unknown() -> None:
    job = SimpleNamespace(
        id=uuid4(),
        user_id=uuid4(),
        garment_id=uuid4(),
        status="queued",
        artifact_key="k",
        provider_job_id=None,
        attempts=1,
    )
    tryon_uow, profile_uow, catalog_uow = _make_tryon_deps(job)

    class _AuthRejectAdapter:
        provider = "fashn_api"
        model_version = "tryon-v1.6"
        pipeline_version = "v1"

        def submit(self, _req: object) -> str:
            raise TryOnError("provider_auth", "Unavailable.", retryable=False)

        def collect(self, _pid: str, **_kwargs: object) -> object:
            raise NotImplementedError

    use_case = ProcessTryOnJobUseCase(
        tryon_uow=tryon_uow,  # type: ignore[arg-type]
        profile_uow=profile_uow,  # type: ignore[arg-type]
        catalog_uow=catalog_uow,  # type: ignore[arg-type]
        adapter=_AuthRejectAdapter(),
        storage=MagicMock(),
    )

    jpeg = _make_jpeg()
    res = await use_case.execute(job.id, user_photo_bytes=jpeg, garment_image_bytes=jpeg)
    assert res.status == "failed"
    assert res.failure_reason == "provider_auth"
    assert tryon_uow.provider_attempts.records[0].status == "FAILED"  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_process_job_keeps_retryable_submit_tryon_error_as_submission_unknown() -> None:
    job = SimpleNamespace(
        id=uuid4(),
        user_id=uuid4(),
        garment_id=uuid4(),
        status="queued",
        artifact_key="k",
        provider_job_id=None,
        attempts=1,
    )
    tryon_uow, profile_uow, catalog_uow = _make_tryon_deps(job)

    class _UnavailableAdapter:
        provider = "fashn_api"
        model_version = "tryon-v1.6"
        pipeline_version = "v1"

        def submit(self, _req: object) -> str:
            raise TryOnError("provider_unavailable", "Busy.", retryable=True)

        def collect(self, _pid: str, **_kwargs: object) -> object:
            raise NotImplementedError

    use_case = ProcessTryOnJobUseCase(
        tryon_uow=tryon_uow,  # type: ignore[arg-type]
        profile_uow=profile_uow,  # type: ignore[arg-type]
        catalog_uow=catalog_uow,  # type: ignore[arg-type]
        adapter=_UnavailableAdapter(),
        storage=MagicMock(),
    )

    jpeg = _make_jpeg()
    res = await use_case.execute(job.id, user_photo_bytes=jpeg, garment_image_bytes=jpeg)
    assert res.status == "submission_unknown"
    assert tryon_uow.provider_attempts.records[0].status == "UNKNOWN"  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_generate_feed_does_not_fabricate_warm_undertone_and_prefers_in_stock_offer() -> None:
    user_id = uuid4()
    garment_id = uuid4()
    now = datetime.now(UTC)

    empty_scalars = SimpleNamespace(all=lambda: [])
    profile_uow = _FakeUoW(
        users=SimpleNamespace(get_by_id=AsyncMock(return_value=SimpleNamespace(id=user_id))),
        body_profiles=SimpleNamespace(get_by_user_id=AsyncMock(return_value=SimpleNamespace(build="regular"))),
        preferences=SimpleNamespace(get_by_user_id=AsyncMock(return_value=None)),
        photos=SimpleNamespace(get_active_photo=AsyncMock(return_value=SimpleNamespace(id=uuid4()))),
        onboarding_profiles=SimpleNamespace(get_by_user_id=AsyncMock(return_value=None)),
        session=SimpleNamespace(scalars=AsyncMock(return_value=empty_scalars)),
    )

    stale_oos = SimpleNamespace(
        price_minor=150000,
        in_stock=False,
        price_checked_at=now - timedelta(days=5),
        last_synced_at=now - timedelta(days=5),
        updated_at=now - timedelta(days=5),
    )
    fresh_instock = SimpleNamespace(
        price_minor=220000,
        in_stock=True,
        price_checked_at=now,
        last_synced_at=now,
        updated_at=now,
    )
    garment = SimpleNamespace(
        id=garment_id,
        category="tops",
        subcategory="shirt",
        brand_id=None,
        display_name="Olive Linen Shirt",
        tryon_supported=True,
    )
    enrichment = SimpleNamespace(
        attributes_json={"dominant_color": "olive", "silhouette": "regular"},
        embedding=None,
    )
    catalog_uow = _FakeUoW(
        enrichments=SimpleNamespace(get_by_garment_id=AsyncMock(return_value=enrichment)),
        canonical_garments=SimpleNamespace(list_feed_candidates=AsyncMock(return_value=[garment])),
        offers=SimpleNamespace(list_for_garment=AsyncMock(return_value=[stale_oos, fresh_instock])),
        images=SimpleNamespace(list_for_garment=AsyncMock(return_value=[])),
        session=SimpleNamespace(get=AsyncMock(return_value=None)),
    )

    use_case = GenerateFeedUseCase(
        profile_uow=profile_uow,  # type: ignore[arg-type]
        catalog_uow=catalog_uow,  # type: ignore[arg-type]
    )
    res = await use_case.execute(GenerateFeedCommand(user_id=user_id, limit=10))
    assert len(res.items) == 1
    assert res.items[0].price_minor == 220000
    assert "warm undertone" not in res.items[0].stylist_explanation.lower()


def test_ranker_guards_non_positive_top_k_and_clamps_lambda() -> None:
    item = ScoredItem(
        item=CandidateItem(
            garment_id=uuid4(),
            category="tops",
            subcategory=None,
            price_minor=1000,
            in_stock=True,
        ),
        compatibility=CompatibilityScore(0.9, 0.9, 0.9, "c", "s"),
        relevance_score=0.9,
    )
    assert PersonalizedRanker.rank_and_diversify([item], top_k=0) == []
    assert PersonalizedRanker.rank_and_diversify([item], top_k=-3) == []
    assert len(PersonalizedRanker.rank_and_diversify([item], top_k=1, diversity_lambda=99.0)) == 1


@pytest.mark.asyncio
async def test_fit_service_missing_chest_body_target_ease_and_case_insensitive_sizes() -> None:
    service = FitRecommendationService()
    product = FitProductInput(
        product_id="p1",
        merchant_id="m1",
        merchant_offer_id="o1",
        category="casual_shirts",
        available_sizes=["s", "m", "l"],
    )
    body_chart = MerchantSizeChartResponse(
        chart_id="sc1",
        merchant_id="m1",
        merchant_name="TestBrand",
        merchant_product_id="p1",
        basis=MeasurementBasis.BODY,
        unit=MeasurementUnit.CM,
        status=SizeChartStatus.VERIFIED,
        is_stale=False,
        source_reference="feed",
        source_revision="v1",
        rows=[
            SizeChartRow(merchant_size="M", chest=Decimal("94.0")),
            SizeChartRow(merchant_size="L", chest=Decimal("97.0")),
        ],
    )

    waist_only = ShopperMeasurementsInput(
        user_id="u1",
        waist_cm=Decimal("80.0"),
        consent_verified=True,
    )
    missing_chest = await service.recommend(
        shopper_measurements=waist_only,
        size_chart=body_chart,
        product=product,
    )
    assert missing_chest.outcome == FitOutcome.INSUFFICIENT_DATA
    assert missing_chest.explanation_code == "CHEST_MEASUREMENT_REQUIRED"

    exact_body = ShopperMeasurementsInput(
        user_id="u1",
        chest_cm=Decimal("94.0"),
        waist_cm=Decimal("80.0"),
        consent_verified=True,
    )
    res = await service.recommend(
        shopper_measurements=exact_body,
        size_chart=body_chart,
        product=product,
    )
    # BODY basis targets 0.0 ease (M), not 6.0 ease (L), and matches lowercase "m".
    assert res.outcome == FitOutcome.RECOMMENDED
    assert res.recommended_size == "M"


def test_size_ranges_from_chart_does_not_mask_zero_min_bound() -> None:
    measurement = SimpleNamespace(
        field_code="CHEST",
        normalized_cm=Decimal("90"),
        minimum_cm=Decimal("0"),
        min_cm=Decimal("85"),
        maximum_cm=Decimal("95"),
        max_cm=Decimal("99"),
        unit=MeasurementUnit.CM,
    )
    chart = SimpleNamespace(
        measurement_basis=MeasurementBasis.BODY,
        merchant_product_id="p1",
        rows=[SimpleNamespace(merchant_size="M", measurements=[measurement])],
    )
    # Explicit minimum_cm=0 must not silently fall through to min_cm=85 via truthiness.
    with pytest.raises(ValidationError):
        _size_ranges_from_chart(chart, None)  # type: ignore[arg-type]
