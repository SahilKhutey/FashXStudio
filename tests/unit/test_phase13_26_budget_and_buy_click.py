"""Phase 13.26 regression tests for VTO budget kill-switch/amount guards and buy-click URL safety."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest

from fashx.commerce_wardrobe.application.create_buy_click import (
    CreateBuyClickCommand,
    CreateBuyClickUseCase,
    validate_retailer_url,
)
from fashx.core.errors import ValidationError
from fashx.tryon.billing.budget_service import TryOnBudgetService
from fashx.tryon.billing.reservations import (
    BudgetExceededError,
    BudgetScope,
    BudgetStatus,
    ReservationStatus,
)


def _scalar_result(obj):
    r = MagicMock()
    r.scalar_one.return_value = obj
    r.scalar_one_or_none.return_value = obj
    return r


@pytest.mark.asyncio
async def test_budget_service_rejects_bad_amounts_and_enforces_suspended_kill_switch() -> None:
    session = SimpleNamespace(execute=AsyncMock(), add=MagicMock(), flush=AsyncMock())
    svc = TryOnBudgetService(session)

    for bad_amount in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(ValueError, match="positive and finite"):
            await svc.reserve_budget(uuid4(), BudgetScope.PLATFORM, "global", bad_amount)

    with pytest.raises(ValueError, match="non-negative and finite"):
        await svc.commit_reservation(uuid4(), Decimal("-0.01"))

    suspended = SimpleNamespace(
        id=uuid4(),
        status=BudgetStatus.SUSPENDED.value,
        hard_limit_amount=Decimal("20.00"),
        current_spend_usd=Decimal("0.00"),
        reserved_spend_usd=Decimal("0.00"),
    )
    session.execute.side_effect = [_scalar_result(suspended), _scalar_result(suspended)]
    with pytest.raises(BudgetExceededError, match="suspended"):
        await svc.reserve_budget(uuid4(), BudgetScope.PLATFORM, "global", Decimal("1.00"))


@pytest.mark.asyncio
async def test_budget_service_marks_exceeded_when_commit_reaches_limit() -> None:
    budget_id = uuid4()
    res_id = uuid4()
    budget = SimpleNamespace(
        id=budget_id,
        status=BudgetStatus.ACTIVE.value,
        hard_limit_amount=Decimal("10.00"),
        current_spend_usd=Decimal("9.00"),
        reserved_spend_usd=Decimal("1.00"),
        updated_at=None,
    )
    reservation = SimpleNamespace(
        id=res_id,
        budget_id=budget_id,
        reserved_amount_usd=Decimal("1.00"),
        status=ReservationStatus.RESERVED.value,
        committed_amount_usd=None,
        updated_at=None,
    )
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[_scalar_result(reservation), _scalar_result(budget)]),
        flush=AsyncMock(),
    )
    svc = TryOnBudgetService(session)
    await svc.commit_reservation(res_id, Decimal("1.00"))

    assert budget.reserved_spend_usd == Decimal("0.0000")
    assert budget.current_spend_usd == Decimal("10.00")
    assert budget.status == BudgetStatus.EXCEEDED.value
    assert reservation.status == ReservationStatus.COMMITTED.value


def test_validate_retailer_url_rejects_non_443_port() -> None:
    with pytest.raises(ValidationError, match="port"):
        validate_retailer_url("https://myntra.com:8443/p/1", allowed_hosts={"myntra.com"})


@pytest.mark.asyncio
async def test_buy_click_preserves_duplicate_merchant_query_params() -> None:
    user_id = uuid4()
    garment_id = uuid4()
    offer_id = uuid4()
    merchant_id = uuid4()
    click_id = uuid4()

    class _Uow:
        def __init__(self, **attrs):
            self.__dict__.update(attrs)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def commit(self):
            return None

    added = []

    def add_click(obj):
        obj.id = click_id
        added.append(obj)

    profile_uow = _Uow(users=SimpleNamespace(get_by_id=AsyncMock(return_value=SimpleNamespace(id=user_id))))
    catalog_uow = _Uow(
        canonical_garments=SimpleNamespace(
            get_by_id=AsyncMock(return_value=SimpleNamespace(id=garment_id, active=True))
        ),
        offers=SimpleNamespace(
            get_by_id=AsyncMock(
                return_value=SimpleNamespace(
                    id=offer_id,
                    garment_id=garment_id,
                    merchant_id=merchant_id,
                    source_product_id="sku-1",
                    status="ACTIVE",
                    takedown_status="NONE",
                    in_stock=True,
                )
            )
        ),
        merchant_products=SimpleNamespace(
            get_by_source_id=AsyncMock(
                return_value=SimpleNamespace(
                    source_url="https://myntra.com/kurta?tag=festive&tag=cotton&utm_source=old",
                    source_id=None,
                )
            )
        ),
    )
    commerce_uow = _Uow(buy_clicks=SimpleNamespace(add=add_click))

    uc = CreateBuyClickUseCase(
        commerce_uow=commerce_uow,
        profile_uow=profile_uow,
        catalog_uow=catalog_uow,
        allowed_hosts={"myntra.com"},
    )
    res = await uc.execute(CreateBuyClickCommand(user_id=user_id, garment_id=garment_id, offer_id=offer_id))
    qs = parse_qs(urlparse(res.redirect_url).query)
    assert qs["tag"] == ["festive", "cotton"]
    assert qs["utm_source"] == ["fashx"]
    assert qs["sub_id"] == [res.tracking_id]
