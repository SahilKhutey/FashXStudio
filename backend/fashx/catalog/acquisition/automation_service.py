"""Automated catalog synchronization, schedule dispatch, and Shopify sync runner."""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from database.models.catalog import CatalogSource, IngestRun
from database.models.commerce_integration import (
    CommerceConnectionStatus,
    CommerceIntegration,
    CommerceSyncCheckpoint,
)
from fashx.catalog.acquisition.contracts_v2 import SyncMode
from fashx.catalog.acquisition.pipeline import AcquisitionPipeline, PipelineRunReport
from fashx.catalog.acquisition.registry import SourceConfig, get_adapter_registry
from fashx.catalog.acquisition.sync_engine import CatalogSyncEngine
from fashx.catalog.acquisition.sync_service import CatalogSyncService
from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.commerce.shopify.adapter import ShopifyCatalogAdapter
from fashx.commerce.shopify.client import ShopifyGraphQLClient
from fashx.core.errors import EntityNotFoundError

logger = logging.getLogger(__name__)


def _apply_async_best_effort(task_attr: str, args: list[str], kwargs: dict[str, Any] | None = None) -> bool:
    """Best-effort enqueue of a Celery ingestion task without blocking request handlers."""
    try:
        from fashx.workers import app as worker_module

        task = getattr(worker_module, task_attr, None)
        if task is None:
            return False
        task.apply_async(
            args=args,
            kwargs=kwargs or {},
            retry=False,
            retry_policy={"max_retries": 0},
            ignore_result=True,
        )
        return True
    except Exception as exc:
        logger.warning("Deferred Celery dispatch for %s(%s): %s", task_attr, args, exc)
        return False


def enqueue_catalog_ingestion(source_id: UUID, run_id: UUID | None = None) -> bool:
    """Enqueue automated catalog ingestion for an approved catalog source."""
    kwargs = {"run_id": str(run_id)} if run_id is not None else {}
    return _apply_async_best_effort("ingest_catalog_feed", [str(source_id)], kwargs)


def enqueue_shopify_checkpoint_sync(checkpoint_id: UUID) -> bool:
    """Enqueue a queued Shopify CommerceSyncCheckpoint for worker execution."""
    return _apply_async_best_effort("sync_shopify_checkpoint", [str(checkpoint_id)])


def enqueue_shopify_webhook_delivery(delivery_id: UUID) -> bool:
    """Enqueue an accepted ShopifyWebhookDelivery for asynchronous processing."""
    return _apply_async_best_effort("process_shopify_webhook_event", [str(delivery_id)])


def resolve_secret_value(secret_ref: str | None) -> str | None:
    """Resolve an integration secret via environment override or AWS Secrets Manager."""
    if not secret_ref or not secret_ref.strip():
        return None

    normalized_env = "FASHX_SECRET_" + re.sub(r"[^A-Z0-9]+", "_", secret_ref.strip().upper()).strip("_")
    env_val = os.getenv(normalized_env)
    if env_val and env_val.strip():
        return env_val.strip()

    try:
        import boto3  # type: ignore[import-not-found]
    except Exception:
        return None

    secret_id = secret_ref.strip().lstrip("/") if secret_ref.strip().startswith("/") else secret_ref.strip()
    try:
        client = boto3.client("secretsmanager")
        resp = client.get_secret_value(SecretId=secret_id)
        secret_str = resp.get("SecretString")
        return str(secret_str).strip() if secret_str else None
    except Exception as exc:
        logger.warning("Unable to resolve secret reference %s: %s", secret_ref, exc)
        return None


def _build_default_shopify_client(shop_domain: str, access_token: str) -> ShopifyGraphQLClient:
    return ShopifyGraphQLClient(shop_domain=shop_domain, access_token=access_token)


def _extract_https_feed_url(source: CatalogSource) -> str | None:
    for candidate in (source.authorization_reference, source.terms_url):
        if not candidate:
            continue
        parsed = urlparse(candidate.strip())
        if parsed.scheme.lower() == "https" and parsed.netloc:
            return candidate.strip()
    return None


async def _find_or_create_ingest_run(
    session: AsyncSession,
    *,
    source: CatalogSource,
    run_id: UUID | None,
) -> IngestRun:
    now = datetime.now(UTC)
    run: IngestRun | None = None
    if run_id is not None:
        run = await session.get(IngestRun, run_id)
    if run is None:
        run = await session.scalar(
            select(IngestRun)
            .where(
                IngestRun.source_id == source.id,
                IngestRun.status == "queued",
            )
            .order_by(IngestRun.started_at.desc())
        )
    if run is None:
        run = IngestRun(
            source_id=source.id,
            merchant_id=source.merchant_id,
            sync_mode="INCREMENTAL",
            status="running",
            started_at=now,
            counts={"fetched": 0, "inserted": 0, "updated": 0, "quarantined": 0},
        )
        session.add(run)
    else:
        run.status = "running"
    await session.flush()
    return run


async def _finalize_run(
    session: AsyncSession,
    *,
    source: CatalogSource,
    run: IngestRun,
    status: str,
    counts: dict[str, Any],
    error: str | None = None,
) -> None:
    now = datetime.now(UTC)
    run.status = status
    run.finished_at = now
    run.counts = counts
    run.error = error
    if status in ("completed", "ok"):
        source.last_successful_sync_at = now
    else:
        source.last_failed_sync_at = now
    await session.commit()


async def execute_catalog_source_sync(
    session_factory: async_sessionmaker[AsyncSession],
    source_id: UUID,
    run_id: UUID | None = None,
    *,
    apply: bool = True,
    adapter_registry: Any | None = None,
    secret_resolver: Callable[[str | None], str | None] | None = None,
    shopify_client_factory: Callable[[str, str], Any] | None = None,
) -> dict[str, Any]:
    """Execute automated catalog ingestion for an approved, cleared CatalogSource."""
    resolve_secret = secret_resolver or resolve_secret_value
    client_factory = shopify_client_factory or _build_default_shopify_client
    registry = adapter_registry or get_adapter_registry()

    async with session_factory() as session:
        source = await session.get(CatalogSource, source_id)
        if source is None:
            raise EntityNotFoundError("CatalogSource", source_id)

        run = await _find_or_create_ingest_run(session, source=source, run_id=run_id)
        is_cleared = (
            source.status == "cleared"
            and bool(source.is_enabled)
            and source.operational_status == "ENABLED"
        )
        if not is_cleared:
            reason = f"source status={source.status}, enabled={source.is_enabled}, operational={source.operational_status}"
            await _finalize_run(
                session,
                source=source,
                run=run,
                status="rejected",
                counts=run.counts or {"fetched": 0, "inserted": 0, "updated": 0, "quarantined": 0},
                error=reason,
            )
            return {
                "source_id": str(source_id),
                "run_id": str(run.id),
                "status": "rejected",
                "reason": reason,
            }

        source_slug = source.slug
        source_kind = source.kind
        adapter_name = source.adapter_name
        merchant_id = source.merchant_id
        credential_secret_ref = source.credential_secret_ref
        sync_mode_str = (run.sync_mode or "INCREMENTAL").upper()
        feed_url = _extract_https_feed_url(source)
        file_drop_ref = source.authorization_reference
        integration: CommerceIntegration | None = None
        if merchant_id is not None:
            integration = await session.scalar(
                select(CommerceIntegration).where(
                    CommerceIntegration.merchant_id == merchant_id,
                    CommerceIntegration.provider == "shopify",
                    CommerceIntegration.status == CommerceConnectionStatus.ACTIVE.value,
                )
            )
        await session.commit()

    sync_mode = SyncMode.FULL if sync_mode_str == "FULL" else SyncMode.INCREMENTAL
    report_counts: dict[str, Any] = {"fetched": 0, "inserted": 0, "updated": 0, "quarantined": 0}
    final_status = "completed"
    final_error: str | None = None

    adapter = None
    owns_adapter = False
    try:
        if source_slug in registry.list_sources():
            adapter = registry.get(source_slug)
        elif (adapter_name == "shopify" or integration is not None) and integration is not None:
            token = resolve_secret(integration.secret_ref or credential_secret_ref)
            if not token:
                raise RuntimeError("Missing Shopify access token for active commerce integration")
            client = client_factory(integration.shop_domain, token)
            adapter = ShopifyCatalogAdapter(
                client,
                source_id=str(source_id),
                source_slug=source_slug,
                shop_domain=integration.shop_domain,
            )
        elif source_kind == "feed_url" and feed_url is not None:
            from fashx.catalog.acquisition.adapters.authorized_http_feed import (
                AuthorizedHttpFeedAdapter,
            )

            host = (urlparse(feed_url).hostname or "").lower()
            if not host:
                raise ValueError(f"Invalid feed URL hostname for source '{source_slug}'")
            adapter = AuthorizedHttpFeedAdapter(
                config=SourceConfig(source_slug=source_slug, name=source_slug, kind=source_kind),
                feed_url=feed_url,
                allowed_hostnames=(host,),
            )
            owns_adapter = True

        if adapter is not None:
            engine = CatalogSyncEngine(session_factory)
            report: PipelineRunReport = await engine.execute_sync(
                source_id=source_id,
                adapter=adapter,
                mode=sync_mode,
                apply=apply,
            )
            report_counts = {
                "fetched": report.total_products,
                "inserted": report.inserted,
                "updated": report.updated,
                "quarantined": report.rejected,
            }
            if not report.success:
                final_status = "partial_failure"
        elif source_kind == "file_drop" and file_drop_ref and merchant_id is not None:
            csv_path = Path(file_drop_ref).resolve()
            drop_root = os.getenv("CATALOG_FILE_DROP_DIR")
            if drop_root:
                allowed_root = Path(drop_root).resolve()
                if not csv_path.is_relative_to(allowed_root):
                    raise ValueError(
                        f"CSV feed path must reside inside CATALOG_FILE_DROP_DIR: {allowed_root}"
                    )
            if csv_path.suffix.lower() != ".csv":
                raise ValueError(f"CSV feed file must use .csv extension: {csv_path.name}")
            if not csv_path.is_file():
                raise FileNotFoundError(f"CSV feed file not found: {csv_path}")
            svc = CatalogSyncService(lambda: CatalogUnitOfWork(session_factory))
            csv_report = await svc.import_csv_feed(
                csv_path,
                source_id=source_id,
                merchant_id=merchant_id,
            )
            report_counts = {
                "fetched": csv_report.products_seen,
                "inserted": csv_report.products_inserted,
                "updated": csv_report.products_updated,
                "quarantined": csv_report.products_rejected,
            }
            if csv_report.errors:
                final_status = "partial_failure"
                final_error = "; ".join(csv_report.errors[:3])
        else:
            final_status = "failed"
            final_error = f"No configured adapter or feed source found for slug='{source_slug}' kind='{source_kind}'"
    except Exception as exc:
        logger.error("Catalog sync failed for source %s: %s", source_id, exc, exc_info=True)
        final_status = "failed"
        final_error = str(exc)[:500]
    finally:
        if owns_adapter and adapter is not None and hasattr(adapter, "close"):
            try:
                await adapter.close()
            except Exception as close_exc:
                logger.warning("Failed closing catalog adapter for source %s: %s", source_id, close_exc)

    async with session_factory() as session:
        src_row = await session.get(CatalogSource, source_id)
        run_row = await session.get(IngestRun, run.id)
        if src_row is not None and run_row is not None:
            await _finalize_run(
                session,
                source=src_row,
                run=run_row,
                status=final_status,
                counts=report_counts,
                error=final_error,
            )

    return {
        "source_id": str(source_id),
        "run_id": str(run.id),
        "status": final_status,
        "counts": report_counts,
        **({"error": final_error} if final_error else {}),
    }


async def execute_shopify_checkpoint_sync(
    session_factory: async_sessionmaker[AsyncSession],
    checkpoint_id: UUID,
    *,
    secret_resolver: Callable[[str | None], str | None] | None = None,
    shopify_client_factory: Callable[[str, str], Any] | None = None,
) -> dict[str, Any]:
    """Execute a queued CommerceSyncCheckpoint against Shopify Admin GraphQL."""
    resolve_secret = secret_resolver or resolve_secret_value
    client_factory = shopify_client_factory or _build_default_shopify_client

    async with session_factory() as session:
        cp = await session.get(CommerceSyncCheckpoint, checkpoint_id)
        if cp is None:
            raise EntityNotFoundError("CommerceSyncCheckpoint", checkpoint_id)

        integration = await session.get(CommerceIntegration, cp.integration_id)
        if integration is None or integration.status != CommerceConnectionStatus.ACTIVE.value:
            cp.status = "FAILED"
            cp.completed_at = datetime.now(UTC)
            await session.commit()
            return {"checkpoint_id": str(checkpoint_id), "status": "FAILED", "reason": "SHOPIFY_CONNECTION_NOT_ACTIVE"}

        source: CatalogSource | None = None
        if integration.source_id is not None:
            source = await session.get(CatalogSource, integration.source_id)
        if source is None:
            source = await session.scalar(
                select(CatalogSource).where(
                    CatalogSource.merchant_id == integration.merchant_id,
                    CatalogSource.status == "cleared",
                    CatalogSource.rights_display.is_(True),
                )
            )
        if source is None or source.status != "cleared" or not source.rights_display:
            cp.status = "FAILED"
            cp.completed_at = datetime.now(UTC)
            await session.commit()
            return {"checkpoint_id": str(checkpoint_id), "status": "FAILED", "reason": "NO_CLEARED_SHOPIFY_SOURCE"}

        cp.status = "RUNNING"
        await session.commit()

        source_id = source.id
        source_slug = source.slug
        shop_domain = integration.shop_domain
        secret_ref = integration.secret_ref
        integration_id = integration.id

    token = resolve_secret(secret_ref)
    if not token:
        async with session_factory() as session:
            cp_err = await session.get(CommerceSyncCheckpoint, checkpoint_id)
            if cp_err is not None:
                cp_err.status = "FAILED"
                cp_err.completed_at = datetime.now(UTC)
                await session.commit()
        return {"checkpoint_id": str(checkpoint_id), "status": "FAILED", "reason": "MISSING_SHOPIFY_TOKEN"}

    client = client_factory(shop_domain, token)
    adapter = ShopifyCatalogAdapter(
        client,
        source_id=str(source_id),
        source_slug=source_slug,
        shop_domain=shop_domain,
    )
    pipeline = AcquisitionPipeline(CatalogUnitOfWork(session_factory))

    try:
        counts = await adapter.sync_into_pipeline(
            acquisition_pipeline=pipeline,
            ingestion_run_id=str(checkpoint_id),
            apply=True,
        )
        now = datetime.now(UTC)
        async with session_factory() as session:
            cp_done = await session.get(CommerceSyncCheckpoint, checkpoint_id)
            integ_done = await session.get(CommerceIntegration, integration_id)
            if cp_done is not None:
                cp_done.fetched_count = int(counts.get("fetched", 0))
                cp_done.accepted_count = int(counts.get("accepted", 0))
                cp_done.rejected_count = int(counts.get("rejected", 0))
                cp_done.failed_count = int(counts.get("failed", 0))
                cp_done.pages_completed = max(1, cp_done.pages_completed + 1)
                cp_done.source_watermark = now
                cp_done.completed_at = now
                cp_done.status = "COMPLETED"
            if integ_done is not None:
                integ_done.last_synced_at = now
            await session.commit()
        return {"checkpoint_id": str(checkpoint_id), "status": "COMPLETED", "counts": counts}
    except Exception as exc:
        logger.error("Shopify checkpoint %s sync failed: %s", checkpoint_id, exc, exc_info=True)
        async with session_factory() as session:
            cp_fail = await session.get(CommerceSyncCheckpoint, checkpoint_id)
            if cp_fail is not None:
                cp_fail.status = "FAILED"
                cp_fail.completed_at = datetime.now(UTC)
                await session.commit()
        return {"checkpoint_id": str(checkpoint_id), "status": "FAILED", "error": str(exc)[:200]}


async def dispatch_due_scheduled_syncs(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    enqueue_fn: Callable[[UUID, UUID], Any] | None = None,
    stale_queued_seconds: int = 60,
) -> dict[str, int]:
    """Dispatch Celery sync tasks for due CatalogSourceSchedules and stalled queued runs."""
    enqueue = enqueue_fn or enqueue_catalog_ingestion
    scheduled_dispatched = 0
    queued_recovered = 0
    now = datetime.now(UTC)
    run_pairs: list[tuple[UUID, UUID]] = []
    checkpoint_ids: list[UUID] = []

    async with session_factory() as session:
        from fashx.catalog.operations.sync_schedule_service import SyncScheduleService

        schedule_svc = SyncScheduleService(session)
        due_schedules = await schedule_svc.get_due_schedules(current_time=now)

        for sched in due_schedules:
            active_run = await session.scalar(
                select(IngestRun).where(
                    IngestRun.source_id == sched.source_id,
                    IngestRun.status.in_(["queued", "running"]),
                )
            )
            if active_run is not None:
                continue
            new_run = IngestRun(
                source_id=sched.source_id,
                merchant_id=sched.merchant_id,
                sync_mode=sched.sync_mode,
                status="queued",
                started_at=now,
                counts={"fetched": 0, "inserted": 0, "updated": 0, "quarantined": 0},
            )
            session.add(new_run)
            await session.flush()
            run_pairs.append((sched.source_id, new_run.id))
            scheduled_dispatched += 1

        # Sweep stale queued runs not yet picked up by a worker
        cutoff = now - timedelta(seconds=stale_queued_seconds)
        stale_runs = (
            await session.scalars(
                select(IngestRun).where(
                    IngestRun.status == "queued",
                    IngestRun.started_at <= cutoff,
                )
            )
        ).all()
        already_scheduled_run_ids = {pair[1] for pair in run_pairs}
        for sr in stale_runs:
            if sr.id not in already_scheduled_run_ids:
                run_pairs.append((sr.source_id, sr.id))
                queued_recovered += 1

        stale_checkpoints = (
            await session.scalars(
                select(CommerceSyncCheckpoint).where(
                    CommerceSyncCheckpoint.status == "QUEUED",
                    CommerceSyncCheckpoint.started_at <= cutoff,
                )
            )
        ).all()
        checkpoint_ids = [cp.id for cp in stale_checkpoints]
        await session.commit()

    for src_id, r_id in run_pairs:
        enqueue(src_id, r_id)
    for cp_id in checkpoint_ids:
        enqueue_shopify_checkpoint_sync(cp_id)

    return {
        "scheduled_dispatched": scheduled_dispatched,
        "queued_recovered": queued_recovered,
        "shopify_checkpoints_recovered": len(checkpoint_ids),
    }
