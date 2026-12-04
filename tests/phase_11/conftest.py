from __future__ import annotations

from collections.abc import Coroutine
from typing import Any
from uuid import uuid4

import pytest

from tests.phase_11.config import IntegrationTestSettings, load_test_settings
from tests.phase_11.factories import (
    SyntheticMerchant,
    SyntheticProduct,
    SyntheticShopper,
    make_merchant_pair,
    make_shopper_pair,
    make_test_products,
)


def run_sync[T](coro: Coroutine[Any, Any, T]) -> T:
    """Step a coroutine synchronously without creating a socketpair event loop."""
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Unexpected await suspension in synchronous test")


class FakeResult:
    def __init__(
        self,
        *,
        scalar: Any = None,
        scalars: list[Any] | None = None,
        rows: list[tuple[Any, ...]] | None = None,
    ) -> None:
        self._scalar = scalar
        self._scalars = scalars or []
        self._rows = rows or []

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> FakeResult:
        return self

    def all(self) -> list[Any]:
        return self._rows if self._rows else self._scalars


class FakeAsyncDB:
    def __init__(self, results: list[FakeResult] | None = None) -> None:
        self._results = list(results or [])
        self.added: list[Any] = []

    def get_bind(self) -> None:
        return None

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def execute(self, _stmt: Any) -> FakeResult:
        if not self._results:
            return FakeResult()
        return self._results.pop(0)


@pytest.fixture
def merchant_pair() -> tuple[SyntheticMerchant, SyntheticMerchant]:
    return make_merchant_pair()


@pytest.fixture
def shopper_pair() -> tuple[SyntheticShopper, SyntheticShopper]:
    return make_shopper_pair()


@pytest.fixture
def product_catalog_fixtures(
    merchant_pair: tuple[SyntheticMerchant, SyntheticMerchant],
) -> dict[str, SyntheticProduct]:
    return make_test_products(merchant_pair[0], merchant_pair[1])


@pytest.fixture
def integration_settings() -> IntegrationTestSettings:
    try:
        return load_test_settings()
    except RuntimeError as exc:
        pytest.skip(str(exc))
