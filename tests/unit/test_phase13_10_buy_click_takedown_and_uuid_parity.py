from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from fashx.account.router import _optional_user_uuid
from fashx.commerce_wardrobe.application.create_buy_click import (
    CreateBuyClickCommand,
    CreateBuyClickUseCase,
)
from fashx.core.errors import ValidationError
from fashx.pilot.router import (
    get_pending_survey,
    join_pilot,
    submit_feedback,
    submit_survey,
)
from fashx.pilot.schemas import JoinPilotRequest, PilotFeedbackRequest, SubmitSurveyRequest
from fashx.security.deps import Principal
from fashx.security.errors import ApiError
from fashx.tryon.router import CreateTryOnJobRequest, submit_tryon_job


def _make_uow() -> MagicMock:
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    return uow


def _bad_principal() -> Principal:
    return Principal(
        user_id="external-non-uuid",
        subject="external-non-uuid",
        roles=frozenset({"user"}),
        issuer="https://idp.example.com",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("offer_status", "takedown_status"),
    [
        ("INACTIVE", "NONE"),
        ("ACTIVE", "PENDING"),
        ("ACTIVE", "REMOVED"),
    ],
)
async def test_create_buy_click_rejects_inactive_or_taken_down_offers(
    offer_status: str,
    takedown_status: str,
) -> None:
    user_id = uuid4()
    garment_id = uuid4()
    offer_id = uuid4()

    profile_uow = _make_uow()
    profile_uow.users.get_by_id = AsyncMock(return_value=SimpleNamespace(id=user_id))

    catalog_uow = _make_uow()
    catalog_uow.canonical_garments.get_by_id = AsyncMock(
        return_value=SimpleNamespace(id=garment_id, active=True)
    )
    catalog_uow.offers.get_by_id = AsyncMock(
        return_value=SimpleNamespace(
            id=offer_id,
            garment_id=garment_id,
            merchant_id=uuid4(),
            source_product_id="sku-1",
            in_stock=True,
            status=offer_status,
            takedown_status=takedown_status,
        )
    )

    commerce_uow = _make_uow()
    uc = CreateBuyClickUseCase(
        commerce_uow,
        profile_uow,
        catalog_uow,
        allowed_hosts={"shop.example.com"},
        is_production=True,
    )

    with pytest.raises(ValidationError, match="no longer available"):
        await uc.execute(
            CreateBuyClickCommand(
                user_id=user_id,
                garment_id=garment_id,
                offer_id=offer_id,
            )
        )


@pytest.mark.asyncio
async def test_create_buy_click_allows_active_non_takedown_offer_and_adds_attribution() -> None:
    user_id = uuid4()
    garment_id = uuid4()
    offer_id = uuid4()
    merchant_id = uuid4()
    source_id = uuid4()

    profile_uow = _make_uow()
    profile_uow.users.get_by_id = AsyncMock(return_value=SimpleNamespace(id=user_id))

    catalog_uow = _make_uow()
    catalog_uow.canonical_garments.get_by_id = AsyncMock(
        return_value=SimpleNamespace(id=garment_id, active=True)
    )
    catalog_uow.offers.get_by_id = AsyncMock(
        return_value=SimpleNamespace(
            id=offer_id,
            garment_id=garment_id,
            merchant_id=merchant_id,
            source_product_id="sku-1",
            in_stock=True,
            status="ACTIVE",
            takedown_status="NONE",
        )
    )
    catalog_uow.merchant_products.get_by_source_id = AsyncMock(
        return_value=SimpleNamespace(
            source_id=source_id,
            source_url="https://shop.example.com/products/kurta",
        )
    )
    catalog_uow.sources.get_by_id = AsyncMock(
        return_value=SimpleNamespace(id=source_id, name="Demo Store", status="cleared")
    )

    commerce_uow = _make_uow()
    created_click_id = uuid4()

    def _add(click: object) -> None:
        click.id = created_click_id  # type: ignore[attr-defined]

    commerce_uow.buy_clicks.add = MagicMock(side_effect=_add)

    uc = CreateBuyClickUseCase(
        commerce_uow,
        profile_uow,
        catalog_uow,
        allowed_hosts={"shop.example.com"},
        is_production=True,
    )
    res = await uc.execute(
        CreateBuyClickCommand(
            user_id=user_id,
            garment_id=garment_id,
            offer_id=offer_id,
        )
    )

    assert res.buy_click_id == created_click_id
    assert "utm_source=fashx" in res.redirect_url
    assert f"sub_id={res.tracking_id}" in res.redirect_url


def test_account_optional_user_uuid_handles_valid_and_external_subjects() -> None:
    uid = uuid4()
    valid = Principal(
        user_id=str(uid),
        subject=str(uid),
        roles=frozenset({"user"}),
        issuer="fashx-local",
    )
    assert _optional_user_uuid(valid) == uid
    assert _optional_user_uuid(_bad_principal()) is None


@pytest.mark.asyncio
async def test_pilot_endpoints_fail_closed_with_401_on_malformed_user_id() -> None:
    bad = _bad_principal()
    for call in (
        join_pilot(payload=JoinPilotRequest(code="ABCD1234"), principal=bad, session=MagicMock()),
        submit_feedback(
            payload=PilotFeedbackRequest(kind="bug", message="broken button"),
            principal=bad,
            session=MagicMock(),
        ),
        get_pending_survey(principal=bad, session=MagicMock()),
        submit_survey(
            payload=SubmitSurveyRequest(
                survey_key="tryon_first",
                answers={"looked_like_me": 4, "trust_for_buying": 4},
            ),
            principal=bad,
            session=MagicMock(),
        ),
    ):
        with pytest.raises(ApiError) as exc_info:
            await call
        assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_submit_tryon_job_fails_closed_with_401_on_malformed_user_id() -> None:
    with patch("fashx.core.flags.is_flag_enabled", new=AsyncMock(return_value=True)):
        with pytest.raises(ApiError) as exc_info:
            await submit_tryon_job(
                request=CreateTryOnJobRequest(garment_id=uuid4(), photo_id=uuid4()),
                idempotency_key="idem-123456",
                tryon_uow=MagicMock(),
                profile_uow=MagicMock(),
                catalog_uow=MagicMock(),
                adapter=MagicMock(),
                dispatcher=MagicMock(),
                principal=_bad_principal(),
            )
    assert exc_info.value.status == 401
