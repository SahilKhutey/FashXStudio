from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class MerchantThemeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_color: str = "#111827"
    border_radius: int = Field(default=8, ge=0, le=32)

    @field_validator("primary_color")
    @classmethod
    def validate_primary_color(cls, value: str) -> str:
        if not _HEX_COLOR_RE.match(value):
            raise ValueError("primary_color must be a 6-digit hex color")
        return value


class MerchantFeatureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    virtual_try_on_enabled: bool = False
    size_guidance_enabled: bool = False
    analytics_enabled: bool = True


class MerchantTenantConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1, le=10)
    theme: MerchantThemeConfig = Field(default_factory=MerchantThemeConfig)
    features: MerchantFeatureConfig = Field(default_factory=MerchantFeatureConfig)
    default_currency: str = Field(default="INR", min_length=3, max_length=3)
    timezone: str = Field(default="Asia/Kolkata", min_length=2, max_length=64)

    @field_validator("default_currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        if not value.isalpha() or not value.isupper():
            raise ValueError("default_currency must be a 3-letter uppercase ISO code")
        return value


def validate_merchant_config(raw: dict[str, Any]) -> dict[str, Any]:
    return MerchantTenantConfig.model_validate(raw).model_dump()
