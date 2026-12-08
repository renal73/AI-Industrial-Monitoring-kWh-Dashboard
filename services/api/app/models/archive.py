"""
Backup and export jobs.

One table serves both kinds because the lifecycle is identical: queued →
running → ready | failed, with a manifest, byte size, checksum and expiry.
Keeping the file *out* of `public/` and streamed through an authorised endpoint
matters: these dumps contain the whole monitoring database.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.raw import Base


class ArchiveJob(Base):
    __tablename__ = "archive_jobs"
    __table_args__ = (
        Index("ix_archive_jobs_kind_started", "kind", "started_at"),
        Index("ix_archive_jobs_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    # backup | export
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    # queued | running | ready | failed
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    # backup modes: full | schema_only | data_only | window
    # export modes: raw | hourly | daily
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="full")

    requested_by: Mapped[str | None] = mapped_column(String(60))
    requested_by_id: Mapped[int | None] = mapped_column(ForeignKey("app_users.id"))

    # Window for exports and window-limited backups (UTC)
    range_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    range_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    options_json: Mapped[dict | None] = mapped_column(JSONB)
    manifest_json: Mapped[dict | None] = mapped_column(JSONB)

    file_name: Mapped[str | None] = mapped_column(String(200))
    file_path: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64))

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    error_summary: Mapped[str | None] = mapped_column(Text)
