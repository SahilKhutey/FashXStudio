from __future__ import annotations

import base64
import hashlib
import hmac

ALLOWED_SHOPIFY_TOPICS: frozenset[str] = frozenset(
    {
        "products/create",
        "products/update",
        "products/delete",
        "inventory_levels/update",
        "app/uninstalled",
        "app/scopes_update",
    }
)


def verify_shopify_webhook(
    *,
    raw_body: bytes,
    supplied_hmac: str | None,
    client_secret: str,
) -> bool:
    """Verify X-Shopify-Hmac-Sha256 against the exact raw request body bytes."""
    if not supplied_hmac or not client_secret:
        return False
    digest = hmac.new(
        client_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, supplied_hmac.strip())
