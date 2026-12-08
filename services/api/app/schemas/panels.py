"""
Pydantic DTOs — field names mirror `apps/web/lib/types.ts` exactly, so the
existing frontend client needs no changes. `null` always means "the meter did
not report this value" and is never coerced to 0 (PRD §7.3).
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PanelStatus = Literal["normal", "warning", "critical", "stale", "offline"]
FreshnessState = Literal["online", "delayed", "offline"]
AlarmSeverity = Literal["warning", "critical"]
AlarmState = Literal["open", "acknowledged", "resolved", "suppressed"]
Role = Literal["ADMIN", "ENGINEERING", "VIEWER"]


class LatestReading(BaseModel):
    Vrn: float | None = None
    Vsn: float | None = None
    Vtn: float | None = None
    Irn: float | None = None
    Isn: float | None = None
    Itn: float | None = None
    Inet: float | None = None
    Ignd: float | None = None
    Vrs: float | None = None
    Vst: float | None = None
    Vtr: float | None = None
    Vavg: float | None = None
    Iavg: float | None = None
    PFavg: float | None = None
    Frequency: float | None = None
    Pr: float | None = None
    Ps: float | None = None
    Pt: float | None = None
    Ptot: float | None = None
    Sr: float | None = None
    Ss: float | None = None
    St: float | None = None
    Stot: float | None = None
    Qr: float | None = None
    Qs: float | None = None
    Qt: float | None = None
    Qtot: float | None = None
    PFr: float | None = None
    PFs: float | None = None
    PFt: float | None = None
    PFtot: float | None = None
    kWh: float | None = None
    kVAh: float | None = None
    kVARh: float | None = None
    thd: float | None = None
    Vgn: float | None = None


class DataQuality(BaseModel):
    is_valid: bool
    warnings: list[str] = Field(default_factory=list)


class PanelSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: int
    slug: str
    display_name: str
    source_name: str
    area_group: str
    status: PanelStatus
    freshness: FreshnessState
    last_seen_at: datetime
    expected_interval_seconds: int
    freshness_age_seconds: int
    latest: LatestReading
    quality: DataQuality


class OverviewTotals(BaseModel):
    panels: int
    normal: int
    warning: int
    critical: int
    stale: int
    offline: int


class OverviewPlant(BaseModel):
    ptot_kw: float | None
    frequency_hz: float | None
    pf_avg: float | None
    energy_today_kwh: float | None


class OverviewDto(BaseModel):
    generated_at: datetime
    totals: OverviewTotals
    plant: OverviewPlant
    open_alarms: int
    critical_alarms: int
    panels_online: int
    data_updated_at: datetime


class HistoryPoint(BaseModel):
    t: datetime
    v: float | None


class ForecastPoint(BaseModel):
    t: datetime
    y_hat: float | None
    y_lo: float | None = None
    y_hi: float | None = None


class HistorySeries(BaseModel):
    slug: str
    metric: str
    unit: str
    from_: datetime = Field(alias="from")
    to: datetime
    points: list[HistoryPoint]
    unit_verified: bool = False
    # --- 4-hour predictive zone (model: trend-damped-lr-v1) -----------------
    # `forecast` is empty when there are too few actual points to extrapolate.
    forecast: list[ForecastPoint] = Field(default_factory=list)
    forecast_from: datetime | None = None
    forecast_hours: float = 0.0
    forecast_model: str | None = None

    model_config = ConfigDict(populate_by_name=True)
