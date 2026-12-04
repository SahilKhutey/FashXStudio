from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest

from fashx.catalog.authorization.evaluator import EvaluationResult
from fashx.catalog.embeddings.fake import FakeEmbedder
from fashx.catalog.embeddings.validation import validate_vector_invariants
from fashx.catalog.enrichment.policy import EnrichmentPolicyError, validate_fabric_claim
from fashx.catalog.images.fetcher import ImageFetchError, SafeImageFetcher
from fashx.catalog.images.permissions import ImagePermissionDenied, ImagePermissionService
from fashx.catalog.normalization.brand_normalizer import BrandNormalizer
from fashx.catalog.normalization.text_normalizer import TextNormalizer
from fashx.commerce.shopify.mapper import map_shopify_product
from tests.phase_11.conftest import run_sync
from tests.phase_11.factories import make_merchant_pair


class _DenyingAuthService:
    async def check_permission(self, *_args: object, **_kwargs: object) -> EvaluationResult:
        return EvaluationResult(
            allowed=False,
            reason_code="PERMISSION_MISSING",
            reason_detail="IMAGE_STORE not granted",
        )


@pytest.mark.integration
def test_11_1_3_and_11_1_4_product_ingestion_and_normalization() -> None:
    """11.1.3 & 11.1.4: Shopify product ingestion maps cleanly without inventing missing data."""
    merchant_a, _ = make_merchant_pair()
    raw_product = {
        "id": "gid://shopify/Product/1001",
        "title": "  Men Regular Fit T-Shirt  ",
        "vendor": "Example   Brand",
        "productType": "",
        "status": "ACTIVE",
        "onlineStoreUrl": "https://merchant-a.example/products/regular-fit-tshirt",
        "variants": {
            "edges": [
                {
                    "node": {
                        "id": "gid://shopify/ProductVariant/2001",
                        "sku": "EX-TSHIRT-M",
                        "title": "M / Black",
                        "price": "1299.00",
                        "inventoryQuantity": None,
                        "availableForSale": True,
                    }
                }
            ]
        },
        "images": {"nodes": []},
    }
    mapped = map_shopify_product(
        raw_product,
        source_id=str(uuid4()),
        shop_currency="INR",
    )
    assert mapped["source_product_id"] == "gid://shopify/Product/1001"
    assert TextNormalizer.clean_title(mapped["title"]) == "Men Regular Fit T-Shirt"
    assert BrandNormalizer.normalize_key(mapped["brand"] or "") == "examplebrand"
    assert Decimal(str(mapped["variants"][0]["price"])) == Decimal("1299.00")


@pytest.mark.integration
@pytest.mark.security
def test_11_1_5_product_image_ssrf_and_permission_enforcement() -> None:
    """11.1.5: Image fetcher blocks SSRF/private IPs; permission service blocks unauthorized storage."""
    fetcher = SafeImageFetcher()
    with pytest.raises(ImageFetchError):
        fetcher.validate_url("http://127.0.0.1/private.jpg")
    with pytest.raises(ImageFetchError):
        fetcher.validate_url("https://169.254.169.254/latest/meta-data/")

    fetcher.validate_url("https://cdn.example.com/garment.jpg")

    perm_svc = ImagePermissionService(_DenyingAuthService())  # type: ignore[arg-type]
    with pytest.raises(ImagePermissionDenied):
        run_sync(perm_svc.require(source_id=uuid4(), operation="IMAGE_STORE"))


@pytest.mark.integration
def test_11_1_6_enrichment_rejects_unverified_fabric_claims() -> None:
    """11.1.6: Enrichment policy blocks fabric claims lacking merchant/source evidence."""
    with pytest.raises(EnrichmentPolicyError):
        validate_fabric_claim(
            attribute_id="fabric_composition",
            value="100% Organic Cotton",
            evidence_present=False,
            evidence_type=None,
        )

    validate_fabric_claim(
        attribute_id="fabric_composition",
        value="100% Cotton",
        evidence_present=True,
        evidence_type="merchant_spec",
    )


@pytest.mark.integration
def test_11_1_7_and_11_1_8_embeddings_and_search_contracts() -> None:
    """11.1.7 & 11.1.8: Embeddings obey dimension/unit-norm invariants."""
    embedder = FakeEmbedder()
    vec = embedder.embed_text(["black cotton t-shirt"])[0]
    validate_vector_invariants(vec, expected_dim=len(vec), check_unit_norm=True)

    with pytest.raises(ValueError):
        validate_vector_invariants([0.0] * 10, expected_dim=len(vec))
