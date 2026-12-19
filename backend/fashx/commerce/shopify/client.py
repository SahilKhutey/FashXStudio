from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

_SHOP_DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9-]*\.myshopify\.com$")


def _parse_retry_after(raw: str | None) -> float | None:
    if not raw or not raw.strip():
        return None
    text = raw.strip()
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return max(0.0, (dt - datetime.now(UTC)).total_seconds())


def validate_shop_domain(shop_domain: str) -> str:
    normalized = shop_domain.strip().lower().rstrip(".")
    if not _SHOP_DOMAIN_RE.match(normalized):
        raise ValueError("Invalid Shopify shop domain")
    return normalized


@dataclass(frozen=True)
class ShopifyResponse:
    data: dict[str, Any]
    throttle: dict[str, Any] | None = None


class ShopifyAPIError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        retry_after: float | None = None,
        reauth_required: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after = retry_after
        self.reauth_required = reauth_required


class ShopifyGraphQLClient:
    """Hardened Shopify Admin GraphQL client (pinned API version, no redirects, throttle-aware)."""

    def __init__(
        self,
        *,
        shop_domain: str,
        access_token: str,
        api_version: str = "2026-10",
        timeout: float = 20.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.shop_domain = validate_shop_domain(shop_domain)
        self.access_token = access_token
        self.api_version = api_version
        self.timeout = timeout
        self._external_client = http_client
        self.base_url = f"https://{self.shop_domain}/admin/api/{api_version}/graphql.json"

    async def execute(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> ShopifyResponse:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Shopify-Access-Token": self.access_token,
        }
        payload_body = {"query": query, "variables": variables or {}}

        if self._external_client is not None:
            response = await self._send(self._external_client, headers, payload_body)
        else:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                response = await self._send(client, headers, payload_body)

        if response.status_code == 401:
            raise ShopifyAPIError(
                "Shopify credentials are invalid or expired",
                status_code=401,
                reauth_required=True,
            )
        if response.status_code == 403:
            raise ShopifyAPIError(
                "Shopify app does not have the required permission",
                status_code=403,
                reauth_required=True,
            )
        if response.status_code == 429:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
            raise ShopifyAPIError(
                "Shopify rate limit reached",
                status_code=429,
                retryable=True,
                retry_after=retry_after,
            )
        if response.status_code >= 500:
            raise ShopifyAPIError(
                "Shopify service temporarily unavailable",
                status_code=response.status_code,
                retryable=True,
            )
        if not response.is_success:
            raise ShopifyAPIError("Shopify request rejected", status_code=response.status_code)

        try:
            payload = response.json()
        except ValueError as exc:
            raise ShopifyAPIError("Invalid Shopify response format") from exc
        if not isinstance(payload, dict):
            raise ShopifyAPIError("Invalid Shopify response format")

        errors = payload.get("errors")
        if errors:
            is_throttled = any(
                isinstance(err, dict)
                and (err.get("extensions") or {}).get("code") == "THROTTLED"
                for err in errors
            )
            raise ShopifyAPIError(
                "Shopify GraphQL throttled" if is_throttled else "Shopify GraphQL returned errors",
                retryable=is_throttled,
            )

        data = payload.get("data")
        if not isinstance(data, dict):
            raise ShopifyAPIError("Shopify GraphQL response has no data object")

        extensions = payload.get("extensions") or {}
        cost = extensions.get("cost") or {}
        return ShopifyResponse(data=data, throttle=cost.get("throttleStatus"))

    async def _send(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        payload_body: dict[str, Any],
    ) -> httpx.Response:
        try:
            return await client.post(self.base_url, headers=headers, json=payload_body)
        except httpx.TimeoutException as exc:
            raise ShopifyAPIError("Shopify request timed out", retryable=True) from exc
        except httpx.RequestError as exc:
            raise ShopifyAPIError("Shopify network request failed", retryable=True) from exc
