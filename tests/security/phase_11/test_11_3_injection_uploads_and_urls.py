from __future__ import annotations

import io
import os

import pytest
from PIL import Image

from fashx.catalog.images.fetcher import ImageFetchError, SafeImageFetcher
from fashx.commerce.shopify.redirect import RedirectDenied, validate_merchant_url
from fashx.media.errors import ImageValidationError
from fashx.media.validation import validate_image
from fashx.tryon.output_validation import is_safe_provider_output_url, validate_provider_output


def _make_valid_jpeg_bytes() -> bytes:
    img = Image.frombytes("RGB", (256, 256), os.urandom(256 * 256 * 3))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


@pytest.mark.security
@pytest.mark.parametrize(
    "sql_like_input",
    [
        "' OR '1'='1",
        "test'--",
        "1 OR 1=1",
        "'; SELECT 1; --",
    ],
)
def test_sec_sql_and_input_rejects_non_uuid_and_treats_sqli_as_data(
    sql_like_input: str,
) -> None:
    """SEC-SQL / SEC-INPUT (11.3.5 & 11.3.6): SQL-like host/URL inputs are rejected cleanly."""
    with pytest.raises(RedirectDenied):
        validate_merchant_url(
            f"https://{sql_like_input}/products",
            approved_host="merchant-a.example",
        )


@pytest.mark.security
def test_sec_upload_size_and_file_content_rejects_polyglot_and_mime_spoof() -> None:
    """SEC-UPLOAD / SEC-SIZE / SEC-FILE (11.3.7-11.3.9): Rejects corrupt, SVG, and spoofed MIME."""
    valid_jpeg = _make_valid_jpeg_bytes()
    validated = validate_image(valid_jpeg, declared_content_type="image/jpeg")
    assert validated.width == 256

    with pytest.raises(ImageValidationError):
        validate_image(b"<svg><script>alert(1)</script></svg>", declared_content_type="image/jpeg")

    with pytest.raises(ImageValidationError):
        validate_image(valid_jpeg, declared_content_type="image/png")

    with pytest.raises(ValueError):
        validate_provider_output(b"not-an-image")


@pytest.mark.security
def test_sec_url_ssrf_and_provider_output_host_allowlist() -> None:
    """SEC-URL (11.3.13): SSRF private IPs and untrusted provider output hosts are blocked."""
    fetcher = SafeImageFetcher()
    with pytest.raises(ImageFetchError):
        fetcher.validate_url("http://127.0.0.1/secret")
    with pytest.raises(ImageFetchError):
        fetcher.validate_url("http://169.254.169.254/latest/meta-data/")

    assert is_safe_provider_output_url("https://cdn.fashn.ai/results/out.png") is True
    assert is_safe_provider_output_url("https://attacker.example/out.png") is False
