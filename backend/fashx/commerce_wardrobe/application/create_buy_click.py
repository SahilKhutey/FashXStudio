from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from uuid import UUID, uuid4

from database.models.commerce_feedback import BuyClick
from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.commerce_wardrobe.repositories.commerce_wardrobe_repository import (
    CommerceWardrobeUnitOfWork,
)
from fashx.core.errors import EntityNotFoundError, ValidationError
from fashx.profile.repositories.profile_repository import ProfileUnitOfWork


def validate_retailer_url(
    raw_url: str,
    allowed_hosts: set[str] | None = None,
    is_production: bool = False,
) -> str:
    """Validates that a retailer destination uses HTTPS, has no credentials, and belongs to an approved host."""
    if not raw_url:
        raise ValidationError("Retailer URL must not be empty", field="redirect_url")

    parsed = urlparse(raw_url)
    if parsed.scheme != "https":
        raise ValidationError("Retailer URL must use HTTPS", field="redirect_url")

    if not parsed.hostname:
        raise ValidationError("Retailer URL has no valid hostname", field="redirect_url")

    hostname = parsed.hostname.lower()
    if " " in hostname or not hostname:
        raise ValidationError("Retailer URL has an invalid hostname", field="redirect_url")

    if parsed.username or parsed.password:
        raise ValidationError(
            "Credentials are not permitted in retailer URLs", field="redirect_url"
        )

    if parsed.port not in (None, 443):
        raise ValidationError(
            "Unapproved port in retailer URL", field="redirect_url"
        )

    if is_production and not allowed_hosts:
        raise ValidationError(
            "Retailer host allowlist must be configured in production", field="redirect_url"
        )

    if allowed_hosts:
        normalized_allowed = {h.lower() for h in allowed_hosts if h.strip()}
        matched = any(hostname == h or hostname.endswith("." + h) for h in normalized_allowed)
        if not matched:
            raise ValidationError(
                f"Retailer host '{hostname}' is not approved", field="redirect_url"
            )

    return raw_url


@dataclass(frozen=True)
class CreateBuyClickCommand:
    user_id: UUID
    garment_id: UUID
    offer_id: UUID


@dataclass(frozen=True)
class CreateBuyClickResult:
    buy_click_id: UUID
    redirect_url: str
    tracking_id: str


class CreateBuyClickUseCase:
    """Orchestrates outbound merchant purchase redirects and affiliate attribution tracking (Rule I12)."""

    def __init__(
        self,
        commerce_uow: CommerceWardrobeUnitOfWork,
        profile_uow: ProfileUnitOfWork,
        catalog_uow: CatalogUnitOfWork,
        allowed_hosts: set[str] | None = None,
        is_production: bool = False,
    ) -> None:
        self.commerce_uow = commerce_uow
        self.profile_uow = profile_uow
        self.catalog_uow = catalog_uow
        self.allowed_hosts = allowed_hosts
        self.is_production = is_production

    async def execute(self, cmd: CreateBuyClickCommand) -> CreateBuyClickResult:
        # 1. Validate User
        async with self.profile_uow:
            user = await self.profile_uow.users.get_by_id(cmd.user_id)
            if user is None:
                raise EntityNotFoundError("User", cmd.user_id)

        # 2. Retrieve Merchant Offer and Destination URL
        async with self.catalog_uow:
            garment = await self.catalog_uow.canonical_garments.get_by_id(cmd.garment_id)
            if garment is None:
                raise EntityNotFoundError("CanonicalGarment", cmd.garment_id)

            if not getattr(garment, "active", True):
                raise ValidationError(
                    f"Garment {cmd.garment_id} is inactive and not available for purchase handoff",
                    field="garment_id",
                )

            offer = await self.catalog_uow.offers.get_by_id(cmd.offer_id)
            if offer is None:
                raise EntityNotFoundError("MerchantOffer", cmd.offer_id)

            if (
                getattr(offer, "status", "ACTIVE") != "ACTIVE"
                or getattr(offer, "takedown_status", "NONE") != "NONE"
            ):
                raise ValidationError(
                    "This merchant offer is no longer available",
                    field="offer_id",
                )

            if not getattr(offer, "in_stock", True):
                raise ValidationError(
                    "This merchant offer is currently out of stock",
                    field="offer_id",
                )

            offer_garment_id = getattr(
                offer, "garment_id", getattr(offer, "canonical_garment_id", None)
            )
            if offer_garment_id and offer_garment_id != cmd.garment_id:
                raise ValidationError(
                    f"Offer {cmd.offer_id} does not belong to garment {cmd.garment_id}",
                    field="offer_id",
                )

            product = await self.catalog_uow.merchant_products.get_by_source_id(
                offer.merchant_id, offer.source_product_id
            )
            if product is None or not getattr(product, "source_url", None):
                raise ValidationError(
                    "Merchant product has no verified purchase destination URL",
                    field="source_url",
                )

            # Check cleared status if product has an associated catalog source
            if getattr(product, "source_id", None) and hasattr(self.catalog_uow, "sources"):
                src = await self.catalog_uow.sources.get_by_id(product.source_id)
                if src and src.status != "cleared":
                    raise ValidationError(
                        f"Catalog source '{src.name}' is not cleared for commerce handoff",
                        field="source_id",
                    )

            raw_destination_url = product.source_url

        # Validate URL scheme, credentials, and allowed hosts
        validate_retailer_url(
            raw_destination_url,
            allowed_hosts=self.allowed_hosts,
            is_production=self.is_production,
        )

        # 3. Generate Tracking ID & Record Click
        tracking_id = f"fashx_{cmd.user_id.hex[:8]}_{uuid4().hex[:10]}"
        async with self.commerce_uow:
            click = BuyClick(
                user_id=cmd.user_id,
                garment_id=cmd.garment_id,
                offer_id=cmd.offer_id,
                affiliate_network="fashx_direct",
                tracking_id=tracking_id,
            )
            self.commerce_uow.buy_clicks.add(click)
            await self.commerce_uow.commit()
            click_id = click.id

        # 4. Construct Attribution URL preserving merchant query parameters
        parsed = urlparse(raw_destination_url)
        attribution_keys = {"utm_source", "utm_medium", "utm_campaign", "sub_id", "click_id"}
        query_items = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=True)
            if k not in attribution_keys
        ]
        query_items.extend(
            [
                ("utm_source", "fashx"),
                ("utm_medium", "app"),
                ("utm_campaign", "vto_purchase"),
                ("sub_id", tracking_id),
                ("click_id", str(click_id)),
            ]
        )

        enriched_query = urlencode(query_items)
        redirect_url = urlunparse(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path,
                parsed.params,
                enriched_query,
                parsed.fragment,
            )
        )

        return CreateBuyClickResult(
            buy_click_id=click_id,
            redirect_url=redirect_url,
            tracking_id=tracking_id,
        )
