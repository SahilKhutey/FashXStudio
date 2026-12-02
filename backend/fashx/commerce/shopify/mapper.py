from __future__ import annotations

from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any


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
        for edge in image_connection.get("edges", [])
    ]

    return {
        "source_id": source_id,
        "source_product_id": product["id"],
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
