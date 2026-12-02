from __future__ import annotations

from typing import Any
from urllib.parse import urlparse


class RedirectDenied(Exception):
    pass


def validate_merchant_url(url: str, *, approved_host: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        raise RedirectDenied("HTTPS_REQUIRED")
    if not parsed.hostname:
        raise RedirectDenied("INVALID_DESTINATION")
    if parsed.username or parsed.password:
        raise RedirectDenied("CREDENTIALS_NOT_ALLOWED")
    if parsed.port not in (None, 443):
        raise RedirectDenied("UNAPPROVED_PORT")
    if parsed.hostname.lower().rstrip(".") != approved_host.lower().rstrip("."):
        raise RedirectDenied("HOST_NOT_APPROVED")
    return url.strip()


async def create_merchant_redirect(
    *,
    offer_id: str,
    authenticated_user_id: str,
    offer_repository: Any,
    permission_service: Any,
    event_service: Any,
) -> str:
    offer = await offer_repository.get_active_offer(offer_id=offer_id)
    if not offer:
        raise RedirectDenied("OFFER_UNAVAILABLE")

    await permission_service.assert_allowed(
        merchant_id=offer.merchant_id,
        source_id=offer.source_id,
        permission="MERCHANT_REDIRECT",
    )
    if not getattr(offer, "product_url", None):
        raise RedirectDenied("DESTINATION_UNAVAILABLE")

    destination = validate_merchant_url(
        offer.product_url,
        approved_host=offer.verified_merchant_host,
    )
    await event_service.record_handoff(
        user_id=authenticated_user_id,
        merchant_id=offer.merchant_id,
        offer_id=offer.id,
        product_id=offer.merchant_product_id,
    )
    return destination
