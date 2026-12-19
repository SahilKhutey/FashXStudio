from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import Response

from fashx.recommendation.application.generate_feed import (
    FeedItemResult,
    GenerateFeedResult,
)
from fashx.recommendation.feed_router import get_feed
from fashx.recommendation.router import get_personalized_feed
from fashx.security.deps import Principal
from fashx.security.errors import ApiError


def _make_item(idx: int, *, tryon_supported: bool = True) -> FeedItemResult:
    return FeedItemResult(
        garment_id=uuid4(),
        category="top",
        subcategory="kurta",
        price_minor=199900 + idx * 100,
        dominant_color="navy",
        silhouette="regular",
        relevance_score=0.9 - idx * 0.05,
        stylist_explanation=f"Explanation {idx}",
        title=f"Garment {idx}",
        brand="Studio One",
        image_url=f"https://cdn.example.com/{idx}.jpg",
        price_updated_at=datetime.now(UTC),
        reason_chips=["Top", "Navy"],
        tryon_supported=tryon_supported,
    )


@pytest.mark.asyncio
async def test_get_feed_paginates_across_multiple_pages_and_caps_offset() -> None:
    user_id = uuid4()
    principal = Principal(
        user_id=str(user_id),
        subject=str(user_id),
        roles=["user"],
        issuer="fashx-local",
    )
    items = [_make_item(i, tryon_supported=(i % 2 == 0)) for i in range(5)]
    captured_limits: list[int] = []

    async def fake_execute(cmd: SimpleNamespace) -> GenerateFeedResult:
        captured_limits.append(cmd.limit)
        return GenerateFeedResult(
            user_id=user_id,
            items=items[: cmd.limit],
            total_candidates=5,
            filtered_candidates=5,
        )

    mock_use_case = MagicMock()
    mock_use_case.execute = AsyncMock(side_effect=fake_execute)

    with patch("fashx.recommendation.feed_router.GenerateFeedUseCase", return_value=mock_use_case):
        page1 = await get_feed(
            response=Response(),
            limit=2,
            diversity=0.7,
            cursor=None,
            principal=principal,
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        )
        page2 = await get_feed(
            response=Response(),
            limit=2,
            diversity=0.7,
            cursor=page1.next_cursor,
            principal=principal,
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        )
        page3 = await get_feed(
            response=Response(),
            limit=2,
            diversity=0.7,
            cursor=page2.next_cursor,
            principal=principal,
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        )
        capped = await get_feed(
            response=Response(),
            limit=2,
            diversity=0.7,
            cursor="99999",
            principal=principal,
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        )

    assert captured_limits == [3, 5, 7, 203]
    assert [i.title for i in page1.items] == ["Garment 0", "Garment 1"]
    assert page1.next_cursor == "2"
    assert [i.title for i in page2.items] == ["Garment 2", "Garment 3"]
    assert page2.next_cursor == "4"
    assert [i.title for i in page3.items] == ["Garment 4"]
    assert page3.next_cursor is None
    assert capped.items == []
    assert capped.next_cursor is None


@pytest.mark.asyncio
async def test_get_feed_rejects_malformed_principal_user_id() -> None:
    principal = Principal(
        user_id="not-a-uuid",
        subject="not-a-uuid",
        roles=["user"],
        issuer="fashx-local",
    )
    with pytest.raises(ApiError) as exc_info:
        await get_feed(
            response=Response(),
            limit=20,
            diversity=0.7,
            cursor=None,
            principal=principal,
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        )
    assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_get_personalized_feed_preserves_tryon_supported_false_and_metadata() -> None:
    user_id = UUID("00000000-0000-0000-0000-000000000123")
    principal = Principal(
        user_id=str(user_id),
        subject=str(user_id),
        roles=["user"],
        issuer="fashx-local",
    )
    item = _make_item(0, tryon_supported=False)

    mock_use_case = MagicMock()
    mock_use_case.execute = AsyncMock(
        return_value=GenerateFeedResult(
            user_id=user_id,
            items=[item],
            total_candidates=1,
            filtered_candidates=1,
        )
    )

    with patch("fashx.recommendation.router.GenerateFeedUseCase", return_value=mock_use_case):
        res = await get_personalized_feed(
            user_id=user_id,
            limit=10,
            diversity=0.7,
            principal=principal,
            profile_uow=MagicMock(),
            catalog_uow=MagicMock(),
        )

    assert len(res.items) == 1
    out = res.items[0]
    assert out.tryon_supported is False
    assert out.title == "Garment 0"
    assert out.brand == "Studio One"
    assert out.image_url == "https://cdn.example.com/0.jpg"
    assert out.reason_chips == ["Top", "Navy"]
