"""
Ingest watchdog: plant-level alarm when acquisition stops writing.

The scraper runs outside FastAPI, so a dead loop or COM-port error shows
nowhere in API logs. Ground truth is `max(times)` in `power_meter` /
`safety`. One event per table, keyed `dedup:INGEST-STALE:<table>`,
anchored to LVMDP (20) / Neutral Ground (22) so the alarm table can render
it. Auto-resolves when data flows again.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AlarmEvent, AlarmRule, PanelDevice
from app.services import timeutil
from app.core.config import settings

RULE_CODE = "INGEST-STALE"

_SOURCES: tuple[tuple[str, str, int], ...] = (
    ("power_meter", "lvmdp", 20),
    ("safety", "neutral-ground", 22),
)


def _rule(db: Session) -> AlarmRule | None:
    return (
        db.query(AlarmRule)
        .filter(AlarmRule.rule_code == RULE_CODE, AlarmRule.is_enabled.is_(True))
        .one_or_none()
    )


def _ensure_rule(db: Session) -> AlarmRule:
    rule = _rule(db)
    if rule is not None:
        return rule
    rule = AlarmRule(
        rule_code=RULE_CODE,
        device_id=None,
        metric_code="ingest_age_s",
        metric_source="ingest",
        operator=">",
        warning_value=300.0,
        critical_value=900.0,
        unit_code="s",
        debounce_samples=1,
        hysteresis=60.0,
        is_enabled=True,
        version=1,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def _max_times(db: Session, table: str) -> Any | None:
    return db.execute(text(f"SELECT max(times) FROM public.{table}")).scalar()


def _next_event_code(db: Session) -> str:
    return f"ALM-{2000 + db.query(AlarmEvent).count() + 1}"


def evaluate_ingest(db: Session) -> dict[str, Any]:
    """Upsert/resolve one INGEST-STALE event per source table. Idempotent."""
    rule = _ensure_rule(db)
    warn = float(rule.warning_value if rule.warning_value is not None else settings.ingest_warn_seconds)
    crit_raw = rule.critical_value if rule.critical_value is not None else settings.ingest_critical_seconds
    crit = float(crit_raw)
    hyst = float(rule.hysteresis if rule.hysteresis is not None else 60.0)

    opened = updated = closed = 0
    devices = {d.slug: d for d in db.query(PanelDevice).all()}
    now = timeutil.now_utc()

    for table, slug, _dev in _SOURCES:
        device = devices.get(slug)
        if device is None:
            continue
        last = _max_times(db, table)
        age = timeutil.age_seconds(last)
        breached = age >= warn
        severity = "critical" if age >= crit else "warning"
        key = f"dedup:{RULE_CODE}:{table}"[:120]

        existing = (
            db.query(AlarmEvent)
            .filter(AlarmEvent.deduplication_key == key)
            .one_or_none()
        )

        if not breached:
            if (
                existing
                and existing.state in ("open", "acknowledged")
                and age <= max(0.0, warn - hyst)
            ):
                existing.state = "resolved"
                existing.resolved_at = now
                closed += 1
            continue

        if existing is None:
            first = timeutil.as_utc(last) or now
            try:
                with db.begin_nested():
                    db.add(
                        AlarmEvent(
                            event_code=_next_event_code(db),
                            alarm_rule_id=rule.id,
                            rule_code=RULE_CODE,
                            device_id=device.device_id,
                            slug=device.slug,
                            metric_code="ingest_age_s",
                            severity=severity,  # type: ignore[arg-type]
                            state="open",
                            measured_value=float(age),
                            threshold_value=float(crit if severity == "critical" else warn),
                            unit_code="s",
                            first_seen_at=first,
                            last_seen_at=now,
                            evidence_start_at=first - timedelta(minutes=30),
                            evidence_end_at=now,
                            rule_snapshot_json={
                                "rule_code": RULE_CODE,
                                "source_table": table,
                                "warning": warn,
                                "critical": crit,
                                "hysteresis": hyst,
                                "version": rule.version,
                            },
                            deduplication_key=key,
                        )
                    )
                opened += 1
            except IntegrityError:
                pass  # another worker won the race
        elif existing.state in ("open", "acknowledged"):
            existing.measured_value = float(age)
            existing.last_seen_at = now
            existing.severity = severity  # type: ignore[assignment]
            existing.threshold_value = float(crit if severity == "critical" else warn)
            existing.evidence_end_at = now
            updated += 1

    db.commit()
    return {"opened": opened, "updated": updated, "closed": closed}


def ingest_status(db: Session) -> dict[str, Any]:
    """Lightweight ages for the health endpoint and the global banner."""
    out: dict[str, Any] = {}
    for table, _slug, _dev in _SOURCES:
        last = _max_times(db, table)
        out[table] = {
            "last_seen_at": timeutil.as_utc(last),
            "age_seconds": timeutil.age_seconds(last),
        }
    return out

