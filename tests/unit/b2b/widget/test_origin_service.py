from __future__ import annotations

from collections.abc import Coroutine
from typing import Any
from uuid import uuid4

import pytest

from fashx.b2b.widget_core.origin_service import normalize_origin, verify_tenant_origin
from fashx.security.errors import ApiError


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class _Result:
    def __init__(self, domains: list[str]) -> None:
        self._domains = domains

    def scalars(self) -> _Result:
        return self

    def all(self) -> list[str]:
        return self._domains


class _FakeOriginDB:
    def __init__(self, domains: list[str]) -> None:
        self._domains = domains

    async def execute(self, _stmt: Any) -> _Result:
        return _Result(self._domains)


def test_normalize_origin_enforces_strict_https_rules() -> None:
    assert normalize_origin("https://Shop.Example.IN") == ("https", "shop.example.in")

    for bad_origin in (
        None,
        "",
        "*",
        "http://shop.example.in",
        "https://shop.example.in:4444",
        "https://user:pass@shop.example.in",
        "https://shop.example.in/path",
        "https://shop.example.in?foo=1",
    ):
        with pytest.raises(ApiError) as exc:
            normalize_origin(bad_origin, require_https=True)
        assert exc.value.status == 403


def test_verify_tenant_origin_checks_verified_domains_and_allowlist() -> None:
    tenant_id = uuid4()
    db = _FakeOriginDB(["shop.merchant.in"])

    ok = _run(
        verify_tenant_origin(
            db,  # type: ignore[arg-type]
            tenant_id=tenant_id,
            origin="https://shop.merchant.in",
            allowed_origins=["https://shop.merchant.in"],
        )
    )
    assert ok == "https://shop.merchant.in"

    with pytest.raises(ApiError):
        _run(
            verify_tenant_origin(
                db,  # type: ignore[arg-type]
                tenant_id=tenant_id,
                origin="https://merchant.in.attacker.com",
            )
        )
