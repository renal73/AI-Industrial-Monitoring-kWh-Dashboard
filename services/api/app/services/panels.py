"""
Panel summaries: latest reading, freshness and status.

Device 22 (Neutral Ground) has no rows in `power_meter` — it only reports Vgn into
`safety`. It is composed here so the API still returns 13 panels, with every other
metric left null (never zero).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import AlarmEvent, PanelDevice
from app.repositories import telemetry
from app.schemas.panels import (
    DataQuality,
    LatestReading,
    OverviewDto,
    OverviewPlant,
    OverviewTotals,
    PanelSummary,
)
from app.services import timeutil


def _group_order(db: Session) -> dict[str, int]:
    rows = db.execute(
        text("SELECT DISTINCT area_group, group_order FROM public.panel_devices")
    ).all()
    return {r[0]: int(r[1]) for r in rows}


def panels(db: Session) -> list[PanelDevice]:
    return (
        db.query(PanelDevice)
        .filter(PanelDevice.is_active.is_(True))
        .order_by(PanelDevice.group_order, PanelDevice.display_order)
        .all()
    )


def panel_by_slug(db: Session, slug: str) -> PanelDevice | None:
    return db.query(PanelDevice).filter(PanelDevice.slug == slug).one_or_none()


def _freshness(age: int, online: int, delayed: int) -> str:
    if age <= online:
        return "online"
    if age <= delayed:
        return "delayed"
    return "offline"


def _status(freshness: str, open_events: list[AlarmEvent]) -> str:
    if freshness == "offline":
        return "offline"
    if freshness == "delayed":
        return "stale"
    if any(e.severity == "critical" for e in open_events):
        return "critical"
    if open_events:
        return "warning"
    return "normal"


def _open_events(db: Session, device_id: int) -> list[AlarmEvent]:
    return (
        db.query(AlarmEvent)
        .filter(
            AlarmEvent.device_id == device_id,
            AlarmEvent.state.in_(("open", "acknowledged")),
        )
        .all()
    )


def summary_for(db: Session, device: PanelDevice) -> PanelSummary:
    warnings: list[str] = []

    if device.source_key == "22" or device.device_id == 22:
        vgn = telemetry.latest_vgn(db, device.device_id)
        reading: dict = {k: None for k in telemetry.READING_KEYS}
        if vgn is None:
            seen_local = None
            age = 10**9
            warnings.append("No Vgn sample for this meter")
        else:
            value, seen_local = vgn
            reading["Vgn"] = value
            age = timeutil.age_seconds(seen_local)
        warnings.append("This meter reports neutral-to-ground voltage only")
    else:
        latest = telemetry.latest_reading(db, device.source_key)
        if latest is None:
            reading = {k: None for k in telemetry.READING_KEYS}
            seen_local = None
            age = 10**9
            warnings.append("No reading for this device")
        else:
            reading, seen_local = latest
            age = timeutil.age_seconds(seen_local)

    freshness = _freshness(
        age, device.online_after_seconds, device.offline_after_seconds
    )
    if freshness == "delayed":
        warnings.append(f"Last sample is {age // 60} min old (delayed)")
    elif freshness == "offline":
        warnings.append(f"No sample for {age // 60} min (offline)")

    events = _open_events(db, device.device_id)
    seen_at = timeutil.as_utc(seen_local) or timeutil.now_utc()

    return PanelSummary(
        device_id=device.device_id,
        slug=device.slug,
        display_name=device.display_name,
        source_name=device.source_name,
        area_group=device.area_group,
        status=_status(freshness, events),  # type: ignore[arg-type]
        freshness=freshness,  # type: ignore[arg-type]
        last_seen_at=seen_at,
        expected_interval_seconds=device.expected_interval_seconds,
        freshness_age_seconds=min(age, 10**9),
        latest=LatestReading(**reading),
        quality=DataQuality(is_valid=not warnings, warnings=warnings),
    )


def all_summaries(db: Session) -> list[PanelSummary]:
    return [summary_for(db, d) for d in panels(db)]
