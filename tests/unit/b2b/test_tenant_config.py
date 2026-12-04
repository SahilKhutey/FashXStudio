from __future__ import annotations

import pytest
from pydantic import ValidationError

from fashx.b2b.tenants.config import MerchantTenantConfig, validate_merchant_config


def test_valid_merchant_config_defaults_and_overrides() -> None:
    defaults = validate_merchant_config({})
    assert defaults["schema_version"] == 1
    assert defaults["default_currency"] == "INR"
    assert defaults["theme"]["primary_color"] == "#111827"

    custom = validate_merchant_config(
        {
            "schema_version": 1,
            "theme": {"primary_color": "#1E293B", "border_radius": 12},
            "features": {
                "virtual_try_on_enabled": True,
                "size_guidance_enabled": True,
                "analytics_enabled": True,
            },
            "default_currency": "USD",
            "timezone": "America/New_York",
        }
    )
    assert custom["features"]["virtual_try_on_enabled"] is True
    assert custom["default_currency"] == "USD"


def test_merchant_config_rejects_secrets_or_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        MerchantTenantConfig.model_validate({"api_key": "sk_live_secret"})

    with pytest.raises(ValidationError):
        MerchantTenantConfig.model_validate({"theme": {"primary_color": "red"}})

    with pytest.raises(ValidationError):
        MerchantTenantConfig.model_validate({"default_currency": "inr"})
