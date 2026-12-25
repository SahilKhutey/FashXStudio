"""Phase 13.28 unit tests: multi-merchant membership listing endpoint."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from fashx.merchant_dashboard.router import list_merchant_memberships
from fashx.security.deps import Principal
from fashx.security.errors import ApiError


@pytest.mark.asyncio
async def test_list_merchant_memberships_rejects_malformed_principal_uuid() -> None:
    db = SimpleNamespace(execute=AsyncMock())
    principal = Principal(user_id="not-a-uuid", subject="sub-1", roles=frozenset())
    with pytest.raises(ApiError) as exc:
        await list_merchant_memberships(principal=principal, db=db)  # type: ignore[arg-type]
    assert exc.value.status == 401
    db.execute.assert_not_called()


@pytest.mark.asyncio
async def test_list_merchant_memberships_returns_active_display_or_name() -> None:
    user_id = uuid4()
    m1_id = uuid4()
    m2_id = uuid4()
    rows = [
        (
            SimpleNamespace(merchant_id=m1_id, role="OWNER"),
            SimpleNamespace(display_name="Alpha Studio", name="Alpha Legal"),
        ),
        (
            SimpleNamespace(merchant_id=m2_id, role="ANALYST"),
            SimpleNamespace(display_name=None, name="Beta Apparel"),
        ),
    ]
    result = SimpleNamespace(all=lambda: rows)
    db = SimpleNamespace(execute=AsyncMock(return_value=result))
    principal = Principal(user_id=str(user_id), subject="sub-2", roles=frozenset())

    out = await list_merchant_memberships(principal=principal, db=db)  # type: ignore[arg-type]
    assert [(x.merchant_id, x.merchant_name, x.role) for x in out] == [
        (m1_id, "Alpha Studio", "OWNER"),
        (m2_id, "Beta Apparel", "ANALYST"),
    ]


@pytest.mark.asyncio
async def test_list_merchant_memberships_returns_empty_list_when_none() -> None:
    result = SimpleNamespace(all=lambda: [])
    db = SimpleNamespace(execute=AsyncMock(return_value=result))
    principal = Principal(user_id=str(uuid4()), subject="sub-3", roles=frozenset())

    out = await list_merchant_memberships(principal=principal, db=db)  # type: ignore[arg-type]
    assert out == []
