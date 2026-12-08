"""Alarm rules, events and the neutral-ground policy."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.raw import Base


class AlarmRule(Base):
    __tablename__ = "alarm_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    device_id: Mapped[int | None] = mapped_column(Integer)
    metric_code: Mapped[str] = mapped_column(String(40), nullable=False)
    # power_meter | safety
    metric_source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="power_meter"
    )
    operator: Mapped[str] = mapped_column(String(8), nullable=False)
    warning_value: Mapped[float | None] = mapped_column(Float)
    critical_value: Mapped[float | None] = mapped_column(Float)
    unit_code: Mapped[str] = mapped_column(String(12), nullable=False, default="")
    debounce_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    hysteresis: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AlarmEvent(Base):
    __tablename__ = "alarm_events"
    __table_args__ = (
        UniqueConstraint("deduplication_key", name="uq_alarm_events_dedup"),
        Index("ix_alarm_events_state_last_seen", "state", "last_seen_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    alarm_rule_id: Mapped[int | None] = mapped_column(ForeignKey("alarm_rules.id"))
    rule_code: Mapped[str] = mapped_column(String(40), nullable=False)
    device_id: Mapped[int] = mapped_column(Integer, nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_code: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(12), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    measured_value: Mapped[float | None] = mapped_column(Float)
    threshold_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit_code: Mapped[str] = mapped_column(String(12), nullable=False, default="")
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_by: Mapped[str | None] = mapped_column(String(60))
    resolve_reason: Mapped[str | None] = mapped_column(Text)
    evidence_start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    evidence_end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    rule_snapshot_json: Mapped[dict | None] = mapped_column(JSONB)
    deduplication_key: Mapped[str] = mapped_column(String(120), nullable=False)


class NeutralGroundPolicy(Base):
    __tablename__ = "neutral_ground_policy"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    limit_volts: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    watch_volts: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    critical_volts: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    hysteresis_volts: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    debounce_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    source_device_id: Mapped[int] = mapped_column(Integer, nullable=False, default=22)
    notify_roles: Mapped[str] = mapped_column(
        String(60), nullable=False, default="ADMIN,ENGINEERING"
    )
    pending_engineering_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
