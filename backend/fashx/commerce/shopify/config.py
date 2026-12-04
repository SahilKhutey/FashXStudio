from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APPROVED_INITIAL_SCOPES: frozenset[str] = frozenset(
    {
        "read_products",
        "read_inventory",
        "read_locations",
    }
)

PROHIBITED_INITIAL_SCOPES: frozenset[str] = frozenset(
    {
        "write_products",
        "write_inventory",
        "read_orders",
        "write_orders",
        "read_customers",
        "write_customers",
    }
)


class ShopifySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SHOPIFY_", extra="ignore")

    api_version: str = "2026-10"
    client_id: str | None = None
    client_secret: str | None = None
    request_timeout_seconds: float = Field(default=20.0, gt=0, le=60)
    max_retries: int = Field(default=3, ge=0, le=5)
    webhook_clock_skew_seconds: int = Field(default=300, ge=30, le=900)
    max_products_per_page: int = Field(default=100, ge=1, le=250)


settings = ShopifySettings()
