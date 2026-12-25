from __future__ import annotations

from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any
from urllib.parse import quote, urlsplit


class NormalizedAvailability(StrEnum):
    IN_STOCK = "IN_STOCK"
    OUT_OF_STOCK = "OUT_OF_STOCK"
    UNKNOWN = "UNKNOWN"
    DISCONTINUED = "DISCONTINUED"
    DELISTED = "DELISTED"
    TAKEDOWN = "TAKEDOWN"
    STALE = "STALE"


def parse_money(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if not amount.is_finite() or amount < 0:
        return None
    return amount


def validate_price(
    amount: Decimal | None,
    currency: str | None,
) -> tuple[bool, str | None]:
    if amount is None:
        return False, "PRICE_MISSING"
    if amount < Decimal("0"):
        return False, "PRICE_NEGATIVE"
    if not amount.is_finite():
        return False, "PRICE_NOT_FINITE"
    if not currency:
        return False, "CURRENCY_MISSING"
    if len(currency) != 3 or not currency.isalpha() or not currency.isupper():
        return False, "CURRENCY_INVALID"
    return True, None


def normalize_availability(
    *,
    tracked: bool,
    available_quantity: int | None,
    product_active: bool,
    freshness_ok: bool,
) -> NormalizedAvailability:
    if not product_active:
        return NormalizedAvailability.DELISTED
    if not freshness_ok:
        return NormalizedAvailability.STALE
    if not tracked or available_quantity is None:
        return NormalizedAvailability.UNKNOWN
    if available_quantity > 0:
        return NormalizedAvailability.IN_STOCK
    return NormalizedAvailability.OUT_OF_STOCK


def map_shopify_product(
    product: dict[str, Any],
    *,
    source_id: str,
    shop_currency: str | None = None,
) -> dict[str, Any]:
    title = (product.get("title") or "").strip()
    if not title:
        raise ValueError("SHOPIFY_PRODUCT_TITLE_MISSING")

    variants_connection = product.get("variants") or {}
    image_connection = product.get("images") or {}
    variants: list[dict[str, Any]] = []

    for edge in variants_connection.get("edges", []):
        variant = edge["node"]
        inv_item = variant.get("inventoryItem") or {}
        variants.append(
            {
                "source_variant_id": variant["id"],
                "title": variant.get("title"),
                "sku": variant.get("sku"),
                "price": parse_money(variant.get("price")),
                "compare_at_price": parse_money(variant.get("compareAtPrice")),
                "currency": shop_currency,
                "available_for_sale": variant.get("availableForSale"),
                "inventory_item_id": inv_item.get("id"),
                "inventory_tracked": inv_item.get("tracked"),
            }
        )

    images = [
        {
            "source_image_url": edge["node"]["url"],
            "alt_text": edge["node"].get("altText"),
            "width": edge["node"].get("width"),
            "height": edge["node"].get("height"),
        }
        for edge in image_connection.get("edges") or []
        if isinstance(edge, dict)
        and isinstance(edge.get("node"), dict)
        and edge["node"].get("url")
    ]

    return {
        "source_id": source_id,
        "source_product_id": product["id"],
        "handle": product.get("handle"),
        "title": title,
        "description": product.get("description"),
        "brand": product.get("vendor"),
        "merchant_product_type": product.get("productType"),
        "source_status": product.get("status"),
        "source_updated_at": product.get("updatedAt"),
        "merchant_product_url": product.get("onlineStoreUrl"),
        "variants": variants,
        "images": images,
    }


def _extract_shopify_sizes(variants: list[dict[str, Any]]) -> tuple[str, ...]:
    sizes: list[str] = []
    for v in variants:
        title = str(v.get("title") or "").strip()
        if title and title.lower() != "default title" and title not in sizes:
            sizes.append(title)
    return tuple(sizes)


def shopify_mapped_to_source_product(
    mapped: dict[str, Any],
    *,
    source_slug: str,
    shop_domain: str,
    currency: str = "INR",
    image_rights: str = "partner_authorized",
    tryon_rights: bool = True,
) -> Any:
    """Convert a mapped Shopify GraphQL product dict into canonical SourceProduct."""
    from fashx.catalog.acquisition.contract import SourceProduct

    variants = list(mapped.get("variants") or [])
    first_price: Decimal | None = None
    eff_currency = currency
    in_stock = True
    if variants:
        for v in variants:
            if v.get("price") is not None and first_price is None:
                first_price = v["price"]
            if v.get("currency") and eff_currency == currency:
                eff_currency = str(v["currency"])
        in_stock = any(bool(v.get("available_for_sale", False)) for v in variants)

    source_status = str(mapped.get("source_status") or "ACTIVE").upper()
    if source_status != "ACTIVE":
        in_stock = False

    price_minor = int((first_price * Decimal("100")).quantize(Decimal("1"))) if first_price is not None else 0
    handle = str(mapped.get("handle") or "").strip()
    product_url = str(mapped.get("merchant_product_url") or "").strip()
    parsed_url = urlsplit(product_url) if product_url else None
    if (
        not product_url
        or parsed_url is None
        or parsed_url.scheme.lower() != "https"
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
    ):
        safe_handle = quote(handle, safe="-_")
        product_url = f"https://{shop_domain}/products/{safe_handle}" if safe_handle else f"https://{shop_domain}"

    images = list(mapped.get("images") or [])
    image_url = images[0].get("source_image_url") if images else None
    category = str(mapped.get("merchant_product_type") or "").strip() or "tops"

    return SourceProduct(
        source_slug=source_slug,
        source_product_id=str(mapped["source_product_id"]),
        title=str(mapped["title"]),
        category=category,
        price_minor=price_minor,
        currency=eff_currency,
        product_url=product_url,
        brand=mapped.get("brand"),
        description=mapped.get("description"),
        image_url=image_url,
        in_stock=in_stock,
        sizes=_extract_shopify_sizes(variants),
        image_rights=image_rights,
        tryon_rights=tryon_rights,
        raw_attributes={"shopify_status": source_status, "handle": handle},
    )


def shopify_webhook_product_to_source_product(
    payload: dict[str, Any],
    *,
    source_slug: str,
    shop_domain: str,
    currency: str = "INR",
    image_rights: str = "partner_authorized",
    tryon_rights: bool = True,
) -> Any:
    """Convert a Shopify REST webhook product payload (create/update) into SourceProduct."""
    raw_id = payload.get("admin_graphql_api_id") or payload.get("id")
    if not raw_id:
        raise ValueError("SHOPIFY_WEBHOOK_PRODUCT_ID_MISSING")

    title = str(payload.get("title") or "").strip()
    if not title:
        raise ValueError("SHOPIFY_PRODUCT_TITLE_MISSING")

    raw_variants = list(payload.get("variants") or [])
    variants: list[dict[str, Any]] = []
    for rv in raw_variants:
        qty = rv.get("inventory_quantity")
        inv_policy = rv.get("inventory_policy")
        tracked = rv.get("inventory_management") is not None
        qty_int: int | None = None
        if qty is not None:
            try:
                qty_int = int(qty)
            except (TypeError, ValueError):
                qty_int = None
        available = True if (not tracked or inv_policy == "continue" or (qty_int is not None and qty_int > 0)) else False
        variants.append(
            {
                "source_variant_id": str(rv.get("admin_graphql_api_id") or rv.get("id") or ""),
                "title": rv.get("title"),
                "sku": rv.get("sku"),
                "price": parse_money(str(rv["price"])) if rv.get("price") is not None else None,
                "currency": currency,
                "available_for_sale": available,
            }
        )

    raw_images = list(payload.get("images") or [])
    if not raw_images and isinstance(payload.get("image"), dict):
        raw_images = [payload["image"]]
    images = [
        {"source_image_url": img.get("src") or img.get("url")}
        for img in raw_images
        if isinstance(img, dict) and (img.get("src") or img.get("url"))
    ]

    mapped = {
        "source_product_id": str(raw_id),
        "handle": payload.get("handle"),
        "title": title,
        "description": payload.get("body_html") or payload.get("description"),
        "brand": payload.get("vendor"),
        "merchant_product_type": payload.get("product_type"),
        "source_status": payload.get("status") or "ACTIVE",
        "merchant_product_url": payload.get("online_store_url") or payload.get("onlineStoreUrl"),
        "variants": variants,
        "images": images,
    }
    return shopify_mapped_to_source_product(
        mapped,
        source_slug=source_slug,
        shop_domain=shop_domain,
        currency=currency,
        image_rights=image_rights,
        tryon_rights=tryon_rights,
    )
