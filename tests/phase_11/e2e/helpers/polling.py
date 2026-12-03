from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable


async def wait_until[T](
    operation: Callable[[], Awaitable[T]],
    predicate: Callable[[T], bool],
    timeout_seconds: float = 180.0,
    interval_seconds: float = 2.0,
) -> T:
    """Poll a read-only async operation until predicate(result) returns True."""
    deadline = time.monotonic() + timeout_seconds
    last_value: T | None = None
    while time.monotonic() < deadline:
        last_value = await operation()
        if predicate(last_value):
            return last_value
        await asyncio.sleep(interval_seconds)
    raise TimeoutError(
        f"Condition not satisfied within {timeout_seconds}s. Last observed value: {last_value!r}"
    )
