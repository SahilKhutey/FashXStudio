from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable

from .client import ShopifyAPIError


async def execute_with_retry[T](
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 4,
    base_delay: float = 1.0,
    maximum_delay: float = 30.0,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    """Bounded exponential backoff + jitter for retryable Shopify read operations."""
    for attempt in range(max_attempts):
        try:
            return await operation()
        except ShopifyAPIError as exc:
            if not exc.retryable or attempt == max_attempts - 1:
                raise
            exponential = min(maximum_delay, base_delay * (2**attempt))
            jitter = random.uniform(0.0, exponential * 0.25)  # noqa: S311
            delay = exponential + jitter
            if exc.retry_after is not None:
                delay = min(maximum_delay, max(delay, max(0.0, exc.retry_after)))
            await sleep_fn(delay)
    raise RuntimeError("Unreachable retry state")
