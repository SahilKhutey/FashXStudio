from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

SecurityResult = Literal["PASS", "FAIL", "BLOCKED", "SKIPPED"]


@dataclass(frozen=True)
class SecurityTestConfig:
    environment: str
    base_url: str
    allow_active_tests: bool
    allow_destructive_tests: bool
    allow_rate_limit_tests: bool


@dataclass
class SecurityTestEvidence:
    test_id: str
    result: SecurityResult
    expected: str
    actual: str
    environment: str
    commit_sha: str
    evidence_reference: str | None = None
    defect_id: str | None = None


@dataclass(frozen=True)
class VendorSecurityReview:
    vendor_name: str
    service_name: str
    business_purpose: str
    data_categories: list[str]
    processes_personal_images: bool
    processes_measurements: bool
    data_regions: list[str]
    subprocessors_reviewed: bool
    deletion_supported: bool
    model_training_policy_reviewed: bool
    dpa_status: str
    security_evidence_reference: str | None
    review_owner: str
    reviewed_on: date
    next_review_on: date
    approval_status: str


def validate_security_environment(config: SecurityTestConfig) -> None:
    """Block active, destructive, or rate-limit security testing in production."""
    if config.environment.strip().lower() == "production":
        if (
            config.allow_active_tests
            or config.allow_destructive_tests
            or config.allow_rate_limit_tests
        ):
            raise RuntimeError(
                "Active security testing is prohibited by this configuration in production."
            )
