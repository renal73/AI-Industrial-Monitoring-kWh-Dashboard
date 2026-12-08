"""
Energy from cumulative counters (PRD §7.4).

`consumption = end_counter − start_counter`. Never sums raw samples. Negative
deltas are reported as `counter_reset`, and a window with too few samples for the
period is reported as `gap` — both visible to the client instead of silently
smoothing the number.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import PanelDevice
from app.repositories import telemetry
from app.schemas.monitoring import EnergySummary
from app.services import timeutil
from app.services.panels import panels

CALCULATION_VERSION = "energy-delta-v1"
# A 30-minute hole in a 5-minute stream means the delta is not trustworthy.
MAX_GAP_FACTOR = 3


def _summarise(
    db: Session, device: PanelDevice, start_local: datetime, end_local: datetime
) -> EnergySummary:
    start_row = telemetry.latest_kwh(db, device.source_key, at_or_before=start_local)
    if start_row is None:
        start_row = telemetry.first_after(db, device.source_key, start_local)
    end_row = telemetry.latest_kwh(db, device.source_key, at_or_before=end_local)

    if start_row is None or end_row is None:
        return EnergySummary(
            slug=device.slug,
            display_name=device.display_name,
            area_group=device.area_group,
            period_start=timeutil.as_utc(start_local) or timeutil.now_utc(),
            period_end=timeutil.as_utc(end_local) or timeutil.now_utc(),
            start_counter_kwh=0.0,
            end_counter_kwh=0.0,
            consumption_kwh=0.0,
            quality_status="gap",
            calculation_version=CALCULATION_VERSION,
        )

    start_kwh = telemetry.safe_float(start_row[0]) or 0.0
    end_kwh = telemetry.safe_float(end_row[0]) or 0.0
    delta = end_kwh - start_kwh

    quality = "ok"
    if delta < 0:
        quality = "counter_reset"
        delta = 0.0
    else:
        span = (end_local - start_local).total_seconds()
        expected = max(1, int(span // max(1, device.expected_interval_seconds)))
        observed = max(1, int(span / max(1.0, (end_row[1] - start_row[1]).total_seconds() or span)))
        if observed < expected / MAX_GAP_FACTOR:
            quality = "gap"

    return EnergySummary(
        slug=device.slug,
        display_name=device.display_name,
        area_group=device.area_group,
        period_start=timeutil.as_utc(start_row[1]) or timeutil.now_utc(),
        period_end=timeutil.as_utc(end_row[1]) or timeutil.now_utc(),
        start_counter_kwh=round(start_kwh, 3),
        end_counter_kwh=round(end_kwh, 3),
        consumption_kwh=round(delta, 3),
        quality_status=quality,  # type: ignore[arg-type]
        calculation_version=CALCULATION_VERSION,
    )


def energy_summary(db: Session, days: int, now: datetime | None = None) -> list[EnergySummary]:
    end_local = timeutil.to_db_local(now or timeutil.now_utc())
    start_local = end_local - timedelta(days=max(1, days))
    out: list[EnergySummary] = []
    for device in panels(db):
        # Device 22 reports no kWh counter at all.
        if device.device_id == 22:
            continue
        out.append(_summarise(db, device, start_local, end_local))
    return out


def today_delta(db: Session) -> float | None:
    """Counter delta since local midnight, used by the overview KPI."""
    now_local = timeutil.now_db_local()
    midnight = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    total = 0.0
    seen = False
    for device in panels(db):
        if device.device_id in (20, 21, 22):
            continue
        start_row = telemetry.latest_kwh(db, device.source_key, at_or_before=midnight)
        end_row = telemetry.latest_kwh(db, device.source_key, at_or_before=now_local)
        if not start_row or not end_row:
            continue
        delta = (telemetry.safe_float(end_row[0]) or 0.0) - (
            telemetry.safe_float(start_row[0]) or 0.0
        )
        if delta > 0:
            total += delta
            seen = True
    return round(total, 3) if seen else None
