from __future__ import annotations

from enum import StrEnum


class MerchantEventName(StrEnum):
    WIDGET_IMPRESSION = "merchant_widget_impression"
    PRODUCT_DETAIL_VIEWED = "merchant_product_detail_viewed"
    TRYON_STARTED = "merchant_tryon_started"
    TRYON_COMPLETED = "merchant_tryon_completed"
    TRYON_FAILED = "merchant_tryon_failed"
    MERCHANT_REDIRECTED = "merchant_redirected"
    PRODUCT_SAVED = "merchant_product_saved"


class MerchantEventSource(StrEnum):
    WIDGET = "widget"
    MOBILE = "mobile"
    PRODUCT_DETAIL = "product_detail"
    TRYON_LIFECYCLE = "tryon_lifecycle"
    REDIRECT_SERVICE = "redirect_service"
    WARDROBE_SERVICE = "wardrobe_service"
