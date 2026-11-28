from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WidgetTheme(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_color: str = Field(default="#111827", pattern=r"^#[0-9A-Fa-f]{6}$")
    text_color: str = Field(default="#FFFFFF", pattern=r"^#[0-9A-Fa-f]{6}$")
    border_radius: int = Field(default=8, ge=0, le=24)
    button_text: str = Field(default="Try it on", min_length=1, max_length=40)


class WidgetFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid")

    virtual_try_on: bool = True
    fit_guidance: bool = False
    analytics: bool = True
    save_result: bool = False
    merchant_cart_handoff: bool = False


class WidgetConfigSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    theme: WidgetTheme = Field(default_factory=WidgetTheme)
    features: WidgetFeatures = Field(default_factory=WidgetFeatures)


class WidgetSessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    widget_id: str = Field(..., min_length=8, max_length=128)
    product_id: str = Field(..., min_length=1, max_length=128)
    offer_id: str | None = Field(default=None, min_length=1, max_length=128)
    widget_version: str = Field(default="2.0.0", max_length=32)
    locale: str = Field(default="en-IN", max_length=16)


class WidgetSessionResponse(BaseModel):
    session_id: UUID
    session_token: str
    expires_at: datetime
    product: dict[str, Any]
    configuration: dict[str, Any]
    privacy: dict[str, Any]


class WidgetConsentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Literal["THIRD_PARTY_VTO_PROCESSING"]
    policy_version: str = Field(..., min_length=1, max_length=32)
    granted: bool


class WidgetUploadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_type: Literal["image/jpeg", "image/png", "image/webp"]
    size_bytes: int = Field(..., gt=0, le=10 * 1024 * 1024)


class WidgetUploadResponse(BaseModel):
    upload_id: UUID
    upload_url: str
    upload_method: Literal["PUT"] = "PUT"
    required_headers: dict[str, str]
    expires_at: datetime


class WidgetTryOnCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    upload_id: UUID
    idempotency_key: str = Field(..., min_length=8, max_length=128)
    selected_variant_id: str | None = Field(default=None, max_length=128)


class VisualDisclosure(BaseModel):
    title: str = "AI-generated Virtual Try-On"
    message: str = (
        "This AI-generated image is a visual simulation. "
        "It does not verify garment measurements, physical fit or comfort."
    )


class FitGuidanceResponse(BaseModel):
    status: Literal["RECOMMENDED", "INSUFFICIENT_DATA", "UNAVAILABLE"]
    recommended_size: str | None = None
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str
    fit_guaranteed: bool = False


class WidgetEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: Literal[
        "WIDGET_LOADED",
        "WIDGET_OPENED",
        "WIDGET_CONSENT_DECLINED",
        "WIDGET_PHOTO_SELECTED",
        "WIDGET_RESULT_VIEWED",
        "WIDGET_CLOSED",
        "WIDGET_ERROR",
    ]
    job_id: UUID | None = None
    context: dict[str, Any] = Field(default_factory=dict)
