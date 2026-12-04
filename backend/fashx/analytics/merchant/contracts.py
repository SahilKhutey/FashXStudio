from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .enums import MerchantEventName, MerchantEventSource


class WidgetImpressionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    widget_session_token: str = Field(..., min_length=16, max_length=512)
    merchant_offer_id: UUID
    placement: str = Field(..., min_length=1, max_length=40)
    widget_version: str = Field(default="2.0.0", max_length=32)
    surface: str = Field(default="product_detail", max_length=40)
    occurred_at: datetime


class ProductDetailViewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    widget_session_token: str | None = Field(default=None, min_length=16, max_length=512)
    merchant_offer_id: UUID
    surface: str = Field(..., min_length=1, max_length=40)
    category: str | None = Field(default=None, max_length=64)
    occurred_at: datetime


class MerchantEventRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    event_name: MerchantEventName
    schema_version: int = 1
    tenant_id: UUID
    occurred_at: datetime
    source: MerchantEventSource
    widget_instance_id: UUID | None = None
    merchant_product_id: UUID | None = None
    merchant_offer_id: UUID | None = None
    canonical_garment_id: UUID | None = None
    tryon_job_id: UUID | None = None
    redirect_id: UUID | None = None
    save_operation_id: UUID | None = None
    session_pseudonym: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)
