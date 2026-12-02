from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4


@dataclass(frozen=True)
class SyntheticMerchant:
    tenant_id: UUID
    owner_user_id: UUID
    slug: str
    name: str
    allowed_domain: str


@dataclass(frozen=True)
class SyntheticShopper:
    user_id: UUID
    email: str


@dataclass(frozen=True)
class SyntheticProduct:
    product_id: UUID
    offer_id: UUID
    source_id: UUID
    merchant_tenant_id: UUID
    title: str
    category: str
    price_amount: Decimal
    currency: str
    vto_permitted: bool


def make_merchant_pair() -> tuple[SyntheticMerchant, SyntheticMerchant]:
    """Create isolated Merchant A (primary) and Merchant B (cross-tenant isolation)."""
    return (
        SyntheticMerchant(
            tenant_id=uuid4(),
            owner_user_id=uuid4(),
            slug="merchant-a-test",
            name="Merchant A Test Store",
            allowed_domain="merchant-a.example",
        ),
        SyntheticMerchant(
            tenant_id=uuid4(),
            owner_user_id=uuid4(),
            slug="merchant-b-test",
            name="Merchant B Test Store",
            allowed_domain="merchant-b.example",
        ),
    )


def make_shopper_pair() -> tuple[SyntheticShopper, SyntheticShopper]:
    """Create isolated Shopper A (primary) and Shopper B (cross-shopper isolation)."""
    return (
        SyntheticShopper(user_id=uuid4(), email="shopper-a-synthetic@example.invalid"),
        SyntheticShopper(user_id=uuid4(), email="shopper-b-synthetic@example.invalid"),
    )


def make_test_products(
    merchant_a: SyntheticMerchant,
    merchant_b: SyntheticMerchant,
) -> dict[str, SyntheticProduct]:
    """Create canonical Product A1, A2, B1, and unsupported X1 fixtures."""
    source_a = uuid4()
    source_b = uuid4()
    return {
        "A1": SyntheticProduct(
            product_id=uuid4(),
            offer_id=uuid4(),
            source_id=source_a,
            merchant_tenant_id=merchant_a.tenant_id,
            title="Synthetic Regular Fit T-Shirt",
            category="TOPS",
            price_amount=Decimal("1299.00"),
            currency="INR",
            vto_permitted=True,
        ),
        "A2": SyntheticProduct(
            product_id=uuid4(),
            offer_id=uuid4(),
            source_id=source_a,
            merchant_tenant_id=merchant_a.tenant_id,
            title="Synthetic Classic Shirt",
            category="TOPS",
            price_amount=Decimal("1999.00"),
            currency="INR",
            vto_permitted=True,
        ),
        "B1": SyntheticProduct(
            product_id=uuid4(),
            offer_id=uuid4(),
            source_id=source_b,
            merchant_tenant_id=merchant_b.tenant_id,
            title="Merchant B Jacket",
            category="OUTERWEAR",
            price_amount=Decimal("3499.00"),
            currency="INR",
            vto_permitted=True,
        ),
        "X1": SyntheticProduct(
            product_id=uuid4(),
            offer_id=uuid4(),
            source_id=source_a,
            merchant_tenant_id=merchant_a.tenant_id,
            title="Unsupported Accessory Watch",
            category="UNSUPPORTED_ACCESSORY",
            price_amount=Decimal("4999.00"),
            currency="INR",
            vto_permitted=False,
        ),
    }
