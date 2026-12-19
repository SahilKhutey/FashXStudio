from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from fashx.api.v1.me import (
    UpdateConsentBody,
    delete_me,
    get_me,
    get_my_consents,
    update_my_consent_alias,
)
from fashx.catalog.search.contracts import (
    SearchInteractionEventRequest,
    SemanticSearchRequest,
    VisualSearchRequest,
)
from fashx.catalog.search.router import (
    record_search_event,
    search_products,
    semantic_search,
    visual_search,
)
from fashx.commerce_wardrobe.router import (
    BuyClickRequest,
    SaveWardrobeRequest,
    TryOnFeedbackRequest,
    create_buy_click,
    list_my_wardrobe,
    remove_from_wardrobe,
    save_to_wardrobe,
    submit_tryon_feedback,
)
from fashx.security.deps import Principal, parse_principal_uuid
from fashx.security.errors import ApiError
from schemas.common.enums import VisualAccuracy


def _bad_principal() -> Principal:
    return Principal(
        user_id="non-uuid-external-sub",
        subject="non-uuid-external-sub",
        roles=frozenset({"user"}),
        issuer="https://idp.example.com",
    )


def test_parse_principal_uuid_accepts_valid_and_rejects_malformed() -> None:
    uid = uuid4()
    good = Principal(
        user_id=str(uid),
        subject=str(uid),
        roles=frozenset({"user"}),
        issuer="fashx-local",
    )
    assert parse_principal_uuid(good) == uid

    with pytest.raises(ApiError) as exc_info:
        parse_principal_uuid(_bad_principal())
    assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_me_endpoints_fail_closed_with_401_on_malformed_user_id() -> None:
    bad = _bad_principal()
    for call in (
        get_me(principal=bad, profile_uow=MagicMock()),
        get_my_consents(principal=bad, profile_uow=MagicMock()),
        update_my_consent_alias(
            data_type="body_photo",
            req=UpdateConsentBody(granted=True),
            principal=bad,
            profile_uow=MagicMock(),
        ),
        delete_me(principal=bad, storage=MagicMock(), uow=MagicMock()),
    ):
        with pytest.raises(ApiError) as exc_info:
            await call
        assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_commerce_wardrobe_endpoints_fail_closed_with_401_on_malformed_user_id() -> None:
    bad = _bad_principal()
    gid = uuid4()
    oid = uuid4()
    for call in (
        save_to_wardrobe(
            request=SaveWardrobeRequest(garment_id=gid),
            principal=bad,
            wardrobe_uow=MagicMock(),
            catalog_uow=MagicMock(),
            tryon_uow=MagicMock(),
        ),
        list_my_wardrobe(principal=bad, wardrobe_uow=MagicMock(), storage=MagicMock()),
        remove_from_wardrobe(item_id=gid, principal=bad, wardrobe_uow=MagicMock()),
        create_buy_click(
            request=BuyClickRequest(garment_id=gid, offer_id=oid),
            principal=bad,
            commerce_uow=MagicMock(),
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        ),
        submit_tryon_feedback(
            request=TryOnFeedbackRequest(
                tryon_job_id=gid,
                visual_accuracy=VisualAccuracy.ACCURATE,
            ),
            principal=bad,
            uow=MagicMock(),
        ),
    ):
        with pytest.raises(ApiError) as exc_info:
            await call
        assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_search_endpoints_reject_malformed_user_id_and_do_not_mask_internal_errors() -> None:
    bad = _bad_principal()
    mock_session = MagicMock()
    mock_session.run_sync = AsyncMock(side_effect=RuntimeError("db password leak"))

    for call in (
        search_products(
            q=None,
            category_id=None,
            brand_id=None,
            color_id=None,
            occasion_id=None,
            size=None,
            min_price=None,
            max_price=None,
            currency="INR",
            in_stock=None,
            sort="relevance",
            limit=20,
            cursor=None,
            session=mock_session,
            principal=bad,
        ),
        semantic_search(
            request=SemanticSearchRequest(query="cotton kurta"),
            session=mock_session,
            principal=bad,
        ),
        visual_search(
            request=VisualSearchRequest(query_image_asset_id=uuid4()),
            session=mock_session,
            principal=bad,
        ),
        record_search_event(
            event_req=SearchInteractionEventRequest(
                session_id=uuid4(),
                event_type="click",
                product_id=uuid4(),
            ),
            session=mock_session,
            principal=bad,
        ),
    ):
        with pytest.raises(ApiError) as exc_info:
            await call
        assert exc_info.value.status == 401

    with patch("fashx.catalog.search.router.search_service.semantic_search"):
        with pytest.raises(RuntimeError, match="db password leak"):
            await semantic_search(
                request=SemanticSearchRequest(query="cotton kurta"),
                session=mock_session,
                principal=None,
            )

    with patch("fashx.catalog.search.router.search_service.visual_search"):
        with pytest.raises(RuntimeError, match="db password leak"):
            await visual_search(
                request=VisualSearchRequest(query_image_asset_id=uuid4()),
                session=mock_session,
                principal=None,
            )
