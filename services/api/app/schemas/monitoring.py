"""Alarm, neutral-ground, energy and AI DTOs (mirror lib/types.ts)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AlarmSeverity = Literal["warning", "critical"]
AlarmState = Literal["open", "acknowledged", "resolved", "suppressed"]
Role = Literal["ADMIN", "ENGINEERING", "VIEWER"]
NeutralGroundLevel = Literal["no_data", "normal", "watch", "above_limit", "critical"]


class AlarmEvent(BaseModel):
    id: str
    rule_code: str
    device_id: int
    slug: str
    display_name: str
    area_group: str
    metric_code: str
    severity: AlarmSeverity
    state: AlarmState
    measured_value: float | None
    threshold_value: float
    unit_code: str
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: datetime | None
    acknowledged_at: datetime | None
    acknowledged_by: str | None
    evidence_start_at: datetime
    evidence_end_at: datetime


class AckRequest(BaseModel):
    # The client sends `by`; the server records the *session* user instead and
    # reports the mismatch through the audit log rather than trusting the body.
    by: str | None = None


class ResolveRequest(BaseModel):
    by: str | None = None
    reason: str = Field(min_length=3, max_length=500)


class NeutralGroundFinding(BaseModel):
    code: str
    severity: Literal["info", "warning", "critical"]
    values: dict[str, float | None] = Field(default_factory=dict)


class NeutralGroundSource(BaseModel):
    slug: str
    display_name: str
    device_id: int


class NeutralGroundSnapshot(BaseModel):
    slug: str
    vgn: float | None
    level: NeutralGroundLevel
    limit_v: float
    critical_v: float
    watch_v: float
    exceed_by_v: float | None
    source: NeutralGroundSource
    source_last_seen_at: datetime
    source_age_seconds: int
    findings: list[NeutralGroundFinding]
    notify_roles: list[Role]
    policy_version: int
    unit_verified: bool = False
    generated_at: datetime


class NeutralGroundPoint(BaseModel):
    t: datetime
    vgn: float | None


class NeutralGroundForecastPoint(BaseModel):
    t: datetime
    y_hat: float | None
    y_lo: float | None = None
    y_hi: float | None = None


class NeutralGroundSeries(BaseModel):
    slug: str
    from_: datetime = Field(alias="from")
    to: datetime
    limit_v: float
    watch_v: float
    critical_v: float
    points: list[NeutralGroundPoint]
    unit_verified: bool = False
    forecast: list[NeutralGroundForecastPoint] = Field(default_factory=list)
    forecast_from: datetime | None = None
    forecast_hours: float = 0.0
    forecast_model: str | None = None

    model_config = {"populate_by_name": True}


class EnergySummary(BaseModel):
    slug: str
    display_name: str
    area_group: str
    period_start: datetime
    period_end: datetime
    start_counter_kwh: float
    end_counter_kwh: float
    consumption_kwh: float
    quality_status: Literal["ok", "gap", "counter_reset"]
    calculation_version: str


class PowerQualityRow(BaseModel):
    slug: str
    display_name: str
    area_group: str
    v_unbalance_pct: float | None
    i_unbalance_pct: float | None
    frequency_hz: float | None
    pf_total: float | None
    thd_pct: float | None
    within_limits: bool | None


class AiInsight(BaseModel):
    id: str
    title: str
    summary: str
    scope: str
    window_start: datetime
    window_end: datetime
    evidence: list[dict[str, str]] = Field(default_factory=list)
    model: str
    created_at: datetime
    expires_at: datetime


class AiAnswer(BaseModel):
    question: str
    answer: str
    panels_used: list[str]
    window_start: datetime
    window_end: datetime
    evidence: list[dict[str, str]]
    insufficient_data: bool


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
