from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPrimaryKeyMixin

JSONBType = JSON().with_variant(JSONB(), "postgresql")


class TryOnJob(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tryon_jobs"
    __table_args__ = (
        Index("ix_tryon_jobs_user_id", "user_id", "created_at"),
        Index("ix_tryon_jobs_status_created", "status", "created_at"),
        Index("ix_tryon_jobs_prov_job", "provider", "provider_job_id"),
        Index("ix_tryon_jobs_recovery", "status", "next_retry_at", "lease_expires_at"),
        Index("ix_tryon_jobs_stale", "status", "heartbeat_at"),
        Index("ix_tryon_jobs_merchant_created", "merchant_id", "created_at"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_tryon_user_idempotency"),
        UniqueConstraint("artifact_key", name="uq_tryon_jobs_artifact_key"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    garment_id: Mapped[UUID] = mapped_column(
        ForeignKey("canonical_garments.id", ondelete="CASCADE")
    )
    merchant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    merchant_offer_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchant_offers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    profile_photo_id: Mapped[UUID] = mapped_column(ForeignKey("user_photos.id", ondelete="CASCADE"))
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    artifact_key: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(64), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    attempts: Mapped[int] = mapped_column(default=1, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    photo_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    garment_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    configuration_hash: Mapped[str] = mapped_column(String(128), default="default", nullable=False)
    queue_name: Mapped[str] = mapped_column(String(128), default="tryon-jobs", nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_job_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    provider_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    validation_policy_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    progress_stage: Mapped[str | None] = mapped_column(
        String(64), default="waiting_for_worker", nullable=True
    )
    lock_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lease_token: Mapped[UUID | None] = mapped_column(nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TryOnArtifact(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tryon_artifacts"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), unique=True
    )
    artifact_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    result_key: Mapped[str] = mapped_column(Text, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(64), nullable=False)
    photo_version: Mapped[int] = mapped_column(nullable=False)
    garment_version: Mapped[int] = mapped_column(nullable=False)
    quality_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    quality_score: Mapped[float | None] = mapped_column(Float)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    content_type: Mapped[str | None] = mapped_column(String(64))
    content_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    quality_reasons: Mapped[list[str] | None] = mapped_column(JSON, default=list, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_image_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    garment_image_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    output_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processing_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    @property
    def safe_quality_reasons(self) -> list[str]:
        return self.quality_reasons or []


class TryOnUsage(Base, UUIDPrimaryKeyMixin):
    """Cost and vendor tracking table. Deliberately has NO user_id or job_id for privacy."""

    __tablename__ = "tryon_usage"

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # completed | failed | retried | cancelled
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(nullable=True)
    cost_usd_est: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)

    __table_args__ = (Index("ix_tryon_usage_created", "created_at"),)


class TryOnInputValidation(Base, UUIDPrimaryKeyMixin):
    """Immutable audit record of image validation outcomes for a tryon job (Phase 07.3)."""

    __tablename__ = "tryon_input_validations"
    __table_args__ = (
        Index("ix_tryon_input_job", "tryon_job_id"),
        Index("ix_tryon_input_asset", "asset_id", "asset_version"),
        Index("ix_tryon_input_status", "status", "validated_at"),
        UniqueConstraint(
            "tryon_job_id",
            "role",
            "asset_id",
            "asset_version",
            "policy_version",
            name="uq_tryon_input_validations_idempotency",
        ),
    )

    tryon_job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(nullable=False)
    asset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    original_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    normalized_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    technical_metadata: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    visual_metadata: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    issues: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    validated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnInputAuthorizationSnapshot(Base, UUIDPrimaryKeyMixin):
    """Time-of-check authorization and consent snapshot for a tryon job (Phase 07.3)."""

    __tablename__ = "tryon_input_authorization_snapshots"
    __table_args__ = (
        Index("ix_tryon_auth_snapshot_job", "tryon_job_id"),
        Index("ix_tryon_auth_snapshot_subject", "subject_id", "authorization_type"),
    )

    tryon_job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), nullable=False
    )
    authorization_type: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_id: Mapped[UUID] = mapped_column(nullable=False)
    permission_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    result: Mapped[str] = mapped_column(String(32), nullable=False)


class TryOnProviderAttempt(Base, UUIDPrimaryKeyMixin):
    """Auditable record of an inference attempt dispatched to a third-party VTO provider (Phase 07.4)."""

    __tablename__ = "tryon_provider_attempts"
    __table_args__ = (
        Index("ix_tryon_provider_attempt_job", "job_id"),
        Index("ix_tryon_provider_attempt_status", "status", "created_at"),
        Index("ix_tryon_provider_attempt_prov_job", "provider", "provider_job_id"),
        UniqueConstraint(
            "job_id",
            "attempt_number",
            name="uq_tryon_provider_attempt_job_num",
        ),
    )

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # PREPARED, SUBMITTING, ACCEPTED, UNKNOWN, COMPLETED, FAILED
    provider_job_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    safe_error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnJobEvent(Base, UUIDPrimaryKeyMixin):
    """Append-only audit event for virtual try-on job state transitions (Phase 07.5)."""

    __tablename__ = "tryon_job_events"
    __table_args__ = (Index("ix_tryon_job_events_job_time", "job_id", "created_at"),)

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_state: Mapped[str | None] = mapped_column(String(50), nullable=True)
    to_state: Mapped[str] = mapped_column(String(50), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    worker_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attempt_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnDeadLetter(Base, UUIDPrimaryKeyMixin):
    """Durable record of failed jobs, exhausted retries, or corrupt payloads for operational triage (Phase 07.5)."""

    __tablename__ = "tryon_dead_letters"
    __table_args__ = (
        Index("ix_tryon_dead_letters_status_created", "status", "created_at"),
    )

    job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    failure_stage: Mapped[str] = mapped_column(String(50), nullable=False)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    error_summary: Mapped[str] = mapped_column(String(500), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    original_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payload_reference: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False, index=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TryOnResultCache(Base, UUIDPrimaryKeyMixin):
    """Durable cache record for reusable Virtual Try-On results (Phase 07.6)."""

    __tablename__ = "tryon_result_cache"
    __table_args__ = (
        Index("ix_tryon_result_cache_key", "cache_key", unique=True),
        Index("ix_tryon_result_cache_owner", "owner_user_id"),
        Index("ix_tryon_result_cache_product", "canonical_product_id"),
        Index("ix_tryon_result_cache_status_expires", "status", "expires_at"),
        Index("ix_tryon_result_cache_meta_expires", "metadata_expires_at"),
    )

    cache_key: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    canonical_product_id: Mapped[UUID] = mapped_column(
        ForeignKey("canonical_garments.id", ondelete="CASCADE"), nullable=False
    )
    shopper_asset_id: Mapped[UUID] = mapped_column(nullable=False)
    shopper_asset_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    garment_asset_id: Mapped[UUID] = mapped_column(nullable=False)
    garment_image_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    shopper_image_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    garment_image_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_model: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    config_version: Mapped[str] = mapped_column(String(64), nullable=False)
    preprocessing_version: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    garment_category: Mapped[str] = mapped_column(String(64), nullable=False)
    output_options_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    result_storage_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    invalidation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    hit_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_hit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TryOnProviderUsage(Base, UUIDPrimaryKeyMixin):
    """Fine-grained audit ledger for third-party inference provider charges (Phase 07.6)."""

    __tablename__ = "tryon_provider_usage"
    __table_args__ = (
        Index("ix_tryon_provider_usage_provider", "provider"),
        Index("ix_tryon_provider_usage_created", "created_at"),
        Index("ix_tryon_provider_usage_job", "tryon_job_id"),
        UniqueConstraint(
            "provider",
            "provider_request_id",
            "operation",
            name="uq_tryon_provider_usage_dedup",
        ),
    )

    tryon_job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_request_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    units_consumed: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=Decimal("1.0"), nullable=False
    )
    unit_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=Decimal("0.0"), nullable=False
    )
    total_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=Decimal("0.0"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_usage_metadata: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnBudget(Base, UUIDPrimaryKeyMixin):
    """Multi-tier budget allocations and spend tracking (Phase 07.6)."""

    __tablename__ = "tryon_budgets"
    __table_args__ = (
        Index("ix_tryon_budgets_scope", "scope_type", "scope_id"),
        Index("ix_tryon_budgets_period", "period", "period_start"),
        UniqueConstraint(
            "scope_type",
            "scope_id",
            "period",
            "period_start",
            name="uq_tryon_budgets_scope_period",
        ),
    )

    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_id: Mapped[str] = mapped_column(String(128), nullable=False)
    period: Mapped[str] = mapped_column(String(32), nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hard_limit_amount: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    warn_threshold_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("70.00"), nullable=False
    )
    crit_threshold_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("90.00"), nullable=False
    )
    current_spend_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    reserved_spend_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TryOnBudgetReservation(Base, UUIDPrimaryKeyMixin):
    """Atomic pre-inference budget reservations (Phase 07.6)."""

    __tablename__ = "tryon_budget_reservations"
    __table_args__ = (
        Index("ix_tryon_reservations_budget", "budget_id"),
        Index("ix_tryon_reservations_job", "tryon_job_id"),
        Index("ix_tryon_reservations_status_expires", "status", "expires_at"),
    )

    budget_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_budgets.id", ondelete="CASCADE"), nullable=False
    )
    tryon_job_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="CASCADE"), nullable=False
    )
    reserved_amount_usd: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="RESERVED", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    committed_amount_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TryOnEvaluationDataset(Base, UUIDPrimaryKeyMixin):
    """Dataset benchmark metadata and protocol release record (Phase 07.7)."""

    __tablename__ = "tryon_evaluation_datasets"
    __table_args__ = (Index("ix_tryon_eval_dataset_version", "version", unique=True),)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    manifest_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_pairs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnEvaluationRun(Base, UUIDPrimaryKeyMixin):
    """Frozen provider/configuration evaluation run (Phase 07.7)."""

    __tablename__ = "tryon_evaluation_runs"
    __table_args__ = (
        Index("ix_tryon_eval_runs_run_id", "run_id", unique=True),
        Index("ix_tryon_eval_runs_dataset", "dataset_version"),
    )

    run_id: Mapped[str] = mapped_column(String(100), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(50), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_model: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    configuration_version: Mapped[str] = mapped_column(String(64), nullable=False)
    preprocessing_version: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), default="default", nullable=False)
    git_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    spending_ceiling_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=Decimal("50.0000"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="RUNNING", nullable=False)
    total_pairs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_pairs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    job_success_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    p95_inference_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=Decimal("0.0000"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TryOnEvaluationItem(Base, UUIDPrimaryKeyMixin):
    """Individual evaluation pair execution record within a benchmark run (Phase 07.7)."""

    __tablename__ = "tryon_evaluation_items"
    __table_args__ = (
        Index("ix_tryon_eval_items_run", "run_id"),
        Index("ix_tryon_eval_items_pair", "pair_id"),
        UniqueConstraint("run_id", "pair_id", name="uq_tryon_eval_items_run_pair"),
    )

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_evaluation_runs.id", ondelete="CASCADE"), nullable=False
    )
    pair_id: Mapped[str] = mapped_column(String(100), nullable=False)
    tryon_job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tryon_jobs.id", ondelete="SET NULL"), nullable=True
    )
    input_validation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    job_status: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_request_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    inference_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_to_end_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=Decimal("0.0000"), nullable=False
    )
    output_storage_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ssim_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    color_delta_e: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnEvaluationRating(Base, UUIDPrimaryKeyMixin):
    """Independent human quality rating for an evaluation item (Phase 07.7)."""

    __tablename__ = "tryon_evaluation_ratings"
    __table_args__ = (
        Index("ix_tryon_eval_ratings_item", "evaluation_item_id"),
        Index("ix_tryon_eval_ratings_reviewer", "reviewer_id"),
        UniqueConstraint(
            "evaluation_item_id", "reviewer_id", name="uq_tryon_eval_ratings_item_reviewer"
        ),
    )

    evaluation_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_evaluation_items.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    garment_preservation: Mapped[int] = mapped_column(Integer, nullable=False)
    body_alignment: Mapped[int] = mapped_column(Integer, nullable=False)
    artifact_quality: Mapped[int] = mapped_column(Integer, nullable=False)
    identity_preservation: Mapped[int] = mapped_column(Integer, nullable=False)
    visual_plausibility: Mapped[int] = mapped_column(Integer, nullable=False)
    non_misleading: Mapped[int] = mapped_column(Integer, nullable=False)
    weighted_score: Mapped[float] = mapped_column(Float, nullable=False)
    critical_issue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnEvaluationCategoryGate(Base, UUIDPrimaryKeyMixin):
    """Category quality gate decision and threshold audit record (Phase 07.7)."""

    __tablename__ = "tryon_evaluation_category_gates"
    __table_args__ = (
        Index("ix_tryon_eval_cat_gates_cat", "category"),
        Index("ix_tryon_eval_cat_gates_run", "run_id"),
        UniqueConstraint("category", "run_id", name="uq_tryon_eval_cat_gates_cat_run"),
    )

    category: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_evaluation_runs.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    job_success_rate: Mapped[float] = mapped_column(Float, nullable=False)
    mean_garment_preservation: Mapped[float] = mapped_column(Float, nullable=False)
    mean_body_alignment: Mapped[float] = mapped_column(Float, nullable=False)
    mean_artifact_quality: Mapped[float] = mapped_column(Float, nullable=False)
    mean_identity_preservation: Mapped[float] = mapped_column(Float, nullable=False)
    mean_visual_plausibility: Mapped[float] = mapped_column(Float, nullable=False)
    mean_non_misleading: Mapped[float] = mapped_column(Float, nullable=False)
    reviewer_rejection_rate: Mapped[float] = mapped_column(Float, nullable=False)
    critical_misleading_count: Mapped[int] = mapped_column(Integer, nullable=False)
    gate_failures: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FitRecommendation(Base, UUIDPrimaryKeyMixin):
    """Evidence-backed size recommendation record separate from visual try-on (Phase 07.8 + 08.3)."""

    __tablename__ = "fit_recommendations"
    __table_args__ = (
        Index("ix_fit_recommendations_user", "user_id"),
        Index("ix_fit_recommendations_product", "product_id"),
        Index("ix_fit_recommendations_created", "created_at"),
        Index("ix_fit_recommendations_offer", "merchant_offer_id"),
        Index("ix_fit_recommendations_chart", "size_chart_id"),
        Index("ix_fit_recommendations_valid", "user_id", "is_valid"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("canonical_garments.id", ondelete="CASCADE"), nullable=False
    )
    merchant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchants.id", ondelete="SET NULL"), nullable=True
    )
    merchant_product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchant_products.id", ondelete="SET NULL"), nullable=True
    )
    merchant_offer_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchant_offers.id", ondelete="SET NULL"), nullable=True
    )
    variant_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_chart_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("product_size_charts.id", ondelete="SET NULL"), nullable=True
    )
    size_chart_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shopper_measurement_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_policy_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fit_algorithm_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fit_preference_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_permission_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    recommendation_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    recommended_size: Mapped[str | None] = mapped_column(String(64), nullable=True)
    alternative_sizes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation_code: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_codes_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, server_default="[]", nullable=False
    )
    evidence_json: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    fit_model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    internal_confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 3), nullable=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    invalidation_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TryOnFeedbackReview(Base, UUIDPrimaryKeyMixin):
    """Internal investigation, triage and root cause classification for try-on complaints (Phase 07.8)."""

    __tablename__ = "tryon_feedback_reviews"
    __table_args__ = (
        Index("ix_tryon_feedback_reviews_feedback", "feedback_id"),
        Index("ix_tryon_feedback_reviews_reviewer", "reviewer_id"),
        Index("ix_tryon_feedback_reviews_status", "status"),
    )

    feedback_id: Mapped[UUID] = mapped_column(
        ForeignKey("tryon_feedback.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    root_cause: Mapped[str | None] = mapped_column(String(64), nullable=True)
    severity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_evaluation_item_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tryon_evaluation_items.id", ondelete="SET NULL"), nullable=True
    )
    category_action_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantVerifiedSizeChart(Base, UUIDPrimaryKeyMixin):
    """Merchant-sourced size chart revision with explicit measurement basis and provenance (Phase 07.8)."""

    __tablename__ = "merchant_verified_size_charts"
    __table_args__ = (
        Index("ix_merchant_size_charts_merchant", "merchant_id"),
        Index("ix_merchant_size_charts_garment", "canonical_garment_id"),
        Index("ix_merchant_size_charts_product", "merchant_product_id"),
        Index("ix_merchant_size_charts_status", "status"),
    )

    merchant_id: Mapped[UUID] = mapped_column(ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    canonical_garment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("canonical_garments.id", ondelete="SET NULL"), nullable=True
    )
    merchant_product_id: Mapped[str] = mapped_column(String(255), nullable=False)
    merchant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    basis: Mapped[str] = mapped_column(String(16), nullable=False)  # BODY | GARMENT
    unit: Mapped[str] = mapped_column(String(8), nullable=False)  # CM | INCH
    status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    source_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    source_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    rows_json: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    chart_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
