from __future__ import annotations

from typing import Any

import httpx


class E2EApi:
    """Centralized HTTPX client for Phase 11.2 E2E tests (redirects disabled)."""

    def __init__(self, base_url: str, token: str | None = None) -> None:
        self.client = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(30.0),
            follow_redirects=False,
            headers={"Accept": "application/json"},
        )
        self.token = token

    def set_token(self, token: str) -> None:
        self.token = token

    def headers(self) -> dict[str, str]:
        if not self.token:
            return {}
        return {"Authorization": f"Bearer {self.token}"}

    async def get(self, path: str, **kwargs: Any) -> httpx.Response:
        headers = {**self.headers(), **kwargs.pop("headers", {})}
        return await self.client.get(path, headers=headers, **kwargs)

    async def post(self, path: str, **kwargs: Any) -> httpx.Response:
        headers = {**self.headers(), **kwargs.pop("headers", {})}
        return await self.client.post(path, headers=headers, **kwargs)

    async def close(self) -> None:
        await self.client.aclose()
