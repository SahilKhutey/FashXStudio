from __future__ import annotations

import hashlib
import io
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import WidgetSession, WidgetUploadReservation, WidgetUploadStatus

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_DIMENSION_PX = 4096
MAX_MEGAPIXELS = 20_000_000

_ALLOWED_FORMATS: dict[str, str] = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


class WidgetUploadService:
    """Session-scoped private upload reservation and byte/image validation."""

    def __init__(self, db: AsyncSession, storage: Any, *, ttl_seconds: int = 300) -> None:
        self.db = db
        self.storage = storage
        self.ttl = timedelta(seconds=ttl_seconds)

    async def create_reservation(
        self,
        *,
        session: WidgetSession,
        content_type: str,
        size_bytes: int,
    ) -> tuple[WidgetUploadReservation, str]:
        if size_bytes <= 0 or size_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="UPLOAD_TOO_LARGE",
            )

        upload_id = uuid4()
        storage_key = f"widget-uploads/{session.tenant_id}/{session.id}/{upload_id}/source"
        now = datetime.now(UTC)
        reservation = WidgetUploadReservation(
            id=upload_id,
            tenant_id=session.tenant_id,
            session_id=session.id,
            storage_key=storage_key,
            content_type=content_type,
            size_bytes=size_bytes,
            status=WidgetUploadStatus.RESERVED.value,
            expires_at=now + self.ttl,
        )
        self.db.add(reservation)
        await self.db.flush()

        create_upload_fn = getattr(self.storage, "create_upload_url", None)
        if callable(create_upload_fn):
            upload_url = str(
                create_upload_fn(
                    storage_key,
                    content_type=content_type,
                    ttl_s=int(self.ttl.total_seconds()),
                )
            )
        else:
            upload_url = f"/internal-upload/{storage_key}"

        return reservation, upload_url

    async def complete_reservation(
        self,
        *,
        session: WidgetSession,
        upload_id: UUID,
    ) -> WidgetUploadReservation:
        reservation = (
            await self.db.execute(
                select(WidgetUploadReservation).where(
                    WidgetUploadReservation.id == upload_id,
                    WidgetUploadReservation.session_id == session.id,
                    WidgetUploadReservation.tenant_id == session.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if reservation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="UPLOAD_NOT_FOUND",
            )

        if reservation.status == WidgetUploadStatus.VALIDATED.value:
            return reservation
        if reservation.status == WidgetUploadStatus.EXPIRED.value:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="UPLOAD_EXPIRED",
            )
        if reservation.status == WidgetUploadStatus.FAILED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="UPLOAD_INVALID",
            )

        now = datetime.now(UTC)
        exp = (
            reservation.expires_at
            if reservation.expires_at.tzinfo is not None
            else reservation.expires_at.replace(tzinfo=UTC)
        )
        if now >= exp:
            reservation.status = WidgetUploadStatus.EXPIRED.value
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="UPLOAD_EXPIRED",
            )

        try:
            raw_bytes = self.storage.get(reservation.storage_key)
        except Exception as exc:
            reservation.status = WidgetUploadStatus.FAILED.value
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="UPLOAD_INVALID",
            ) from exc

        if not raw_bytes or len(raw_bytes) > MAX_UPLOAD_BYTES:
            reservation.status = WidgetUploadStatus.FAILED.value
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="UPLOAD_TOO_LARGE",
            )

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img_format = (img.format or "").upper()
                detected_mime = _ALLOWED_FORMATS.get(img_format)
                if detected_mime is None or detected_mime != reservation.content_type:
                    raise ValueError("Unsupported or mismatched image format")
                width, height = img.size
                if (
                    width <= 0
                    or height <= 0
                    or width > MAX_DIMENSION_PX
                    or height > MAX_DIMENSION_PX
                    or (width * height) > MAX_MEGAPIXELS
                ):
                    raise ValueError("Image dimensions exceed policy limits")

                # Decode fully and strip EXIF/GPS metadata before re-persisting normalized bytes
                img.load()
                transposed = ImageOps.exif_transpose(img) or img
                out_buf = io.BytesIO()
                save_format = "JPEG" if img_format == "JPEG" else img_format
                if save_format == "JPEG" and transposed.mode not in ("RGB", "L"):
                    transposed = transposed.convert("RGB")
                width, height = transposed.size
                transposed.save(out_buf, format=save_format)
                clean_bytes = out_buf.getvalue()
        except Exception as exc:
            reservation.status = WidgetUploadStatus.FAILED.value
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="UPLOAD_INVALID",
            ) from exc

        self.storage.put(
            reservation.storage_key,
            clean_bytes,
            content_type=reservation.content_type,
        )
        reservation.sha256_hex = hashlib.sha256(clean_bytes).hexdigest()
        reservation.width_px = width
        reservation.height_px = height
        reservation.size_bytes = len(clean_bytes)
        reservation.status = WidgetUploadStatus.VALIDATED.value
        reservation.validated_at = now
        return reservation
