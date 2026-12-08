"""
Rule evaluation → alarm events.

Each enabled rule is checked against the newest sample. A breach upserts **one**
event keyed `dedup:<rule>:<device>`; the UNIQUE constraint plus a savepoint makes a
concurrent or repeated run harmless (ARCH §3.4 idempotency).

Hysteresis: a breach clears only after the value moves past `threshold ∓ hysteresis`,
so a value hovering on the limit does not flap.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AlarmEvent, AlarmRule, PanelDevice
from app.repositories import telemetry
from app.services import timeutil

_METRIC_BY_COLUMN = {col: name for name, (col, _u) in telemetry.METRIC_COLUMNS.items()}


def _metric_value(
    db: Session, device: PanelDevice, rule: AlarmRule
) -> tuple[float | None, datetime | None]:
    if rule.metric_source == "safety":
        row = telemetry.latest_vgn(db, device.device_id)
        return (row[0], row[1]) if row else (None, None)

    latest = telemetry.latest_reading(db, device.source_key)
    if latest is None:
        return None, None
    reading, seen = latest
    key = _METRIC_BY_COLUMN.get(rule.metric_code)
    if key is None:
        return None, seen
    return reading.get(key), seen


def _breached(value: float, rule: AlarmRule) -> tuple[bool, float, str] | None:
    """Return (breached, threshold, severity) for one value."""
    warning = rule.warning_value
    critical = rule.critical_value
    if warning is None:
        return None

    if rule.operator in (">", ">="):
        if critical is not None and value >= critical:
            return True, critical, "critical"
        return (value >= warning), warning, "warning"
    if rule.operator in ("<", "<="):
        if critical is not None and value <= critical:
            return True, critical, "critical"
        return (value <= warning), warning, "warning"
    if rule.operator == "!=":
        # Frequency band: `warning` is the lower bound and `critical` the outer one.
        if critical is not None and value < critical:
            return True, warning, "critical"
        return (value < warning), warning, "warning"
    return None


def _cleared(value: float, rule: AlarmRule, threshold: float) -> bool:
    if rule.operator in (">", ">="):
        return value <= threshold - rule.hysteresis
    if rule.operator in ("<", "<=", "!="):
        return value >= threshold + rule.hysteresis
    return False


def _breach_start(
    db: Session, device: PanelDevice, rule: AlarmRule, seen: datetime, threshold: float
) -> datetime:
    """Walk back through samples to find when the current breach began."""
    if rule.metric_source != "power_meter":
        return seen
    column = rule.metric_code
    if column not in {c for c, _u in telemetry.METRIC_COLUMNS.values()}:
        return seen
    op = ">=" if rule.operator in (">", ">=") else "<="
    row = db.execute(
        text(
            f"SELECT times FROM public.power_meter "
            f"WHERE device_id = :key AND times <= :seen AND {column} {op} :thr "
            "ORDER BY times DESC LIMIT 1"
        ),
        {"key": device.source_key, "seen": seen, "thr": threshold},
    ).first()
    return row[0] if row else seen


def _next_code(db: Session) -> str:
    return f"ALM-{2000 + db.query(AlarmEvent).count() + 1}"


def evaluate(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Evaluate every enabled rule; returns counters for the job log."""
    opened = updated = closed = skipped = 0
    rules = db.query(AlarmRule).filter(AlarmRule.is_enabled.is_(True)).all()
    devices = {
        d.device_id: d
        for d in db.query(PanelDevice).filter(PanelDevice.is_active.is_(True))
    }

    for rule in rules:
        if rule.metric_source == "app":
            continue  # freshness rules belong to the freshness scan

        targets = (
            [devices[rule.device_id]]
            if rule.device_id is not None and rule.device_id in devices
            else list(devices.values())
        )
        for device in targets:
            value, seen = _metric_value(db, device, rule)
            if value is None or seen is None:
                skipped += 1
                continue

            verdict = _breached(float(value), rule)
            if verdict is None:
                skipped += 1
                continue
            breached, threshold, severity = verdict
            key = f"dedup:{rule.rule_code}:{device.device_id}"[:120]

            existing = (
                db.query(AlarmEvent)
                .filter(AlarmEvent.deduplication_key == key)
                .one_or_none()
            )

            if not breached:
                if (
                    existing
                    and existing.state in ("open", "acknowledged")
                    and _cleared(float(value), rule, threshold)
                ):
                    existing.state = "resolved"
                    existing.resolved_at = timeutil.now_utc()
                    closed += 1
                continue

            if existing is None:
                start = _breach_start(db, device, rule, seen, threshold)
                payload: dict[str, Any] = {}
                try:
                    with db.begin_nested():
                        db.add(
                            AlarmEvent(
                                event_code=_next_code(db),
                                alarm_rule_id=rule.id,
                                rule_code=rule.rule_code,
                                device_id=device.device_id,
                                slug=device.slug,
                                metric_code=rule.metric_code,
                                severity=severity,
                                state="open",
                                measured_value=round(float(value), 4),
                                threshold_value=float(threshold),
                                unit_code=rule.unit_code,
                                first_seen_at=timeutil.as_utc(start)
                                or timeutil.now_utc(),
                                last_seen_at=timeutil.as_utc(seen)
                                or timeutil.now_utc(),
                                evidence_start_at=timeutil.as_utc(
                                    start - timedelta(minutes=30)
                                )
                                or timeutil.now_utc(),
                                evidence_end_at=timeutil.as_utc(seen)
                                or timeutil.now_utc(),
                                rule_snapshot_json={
                                    "rule_code": rule.rule_code,
                                    "operator": rule.operator,
                                    "warning": rule.warning_value,
                                    "critical": rule.critical_value,
                                    "hysteresis": rule.hysteresis,
                                    "version": rule.version,
                                },
                                deduplication_key=key,
                            )
                        )
                        payload["opened"] = True
                    opened += 1
                except IntegrityError:
                    skipped += 1  # another run won the race; nothing to do
            elif existing.state in ("open", "acknowledged"):
                existing.measured_value = round(float(value), 4)
                existing.last_seen_at = timeutil.as_utc(seen) or timeutil.now_utc()
                existing.severity = severity
                existing.evidence_end_at = timeutil.as_utc(seen) or timeutil.now_utc()
                updated += 1

    db.commit()
    return {"opened": opened, "updated": updated, "closed": closed, "skipped": skipped}

