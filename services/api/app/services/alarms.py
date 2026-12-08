"""
Alarm lifecycle (PRD §7.7, §10.3).

A continuous breach updates **one** event: `deduplication_key` is
`{rule}:{device}:{state}`-style and enforced by a UNIQUE constraint, so a worker
re-run cannot create duplicates (ARCH §3.4).

Acknowledgement always records the **session** user; the `by` value the frontend
sends is deliberately ignored (it is client-controlled and would allow spoofing).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import AlarmEvent, AlarmRule, PanelDevice
from app.repositories import telemetry
from app.schemas.monitoring import AlarmEvent as AlarmEventDto
from app.services import timeutil


def _to_dto(event: AlarmEvent, device: PanelDevice) -> AlarmEventDto:
    return AlarmEventDto(
        id=event.event_code,
        rule_code=event.rule_code,
        device_id=event.device_id,
        slug=event.slug,
        display_name=device.display_name,
        area_group=device.area_group,
        metric_code=event.metric_code,
        severity=event.severity,  # type: ignore[arg-type]
        state=event.state,  # type: ignore[arg-type]
        measured_value=event.measured_value,
        threshold_value=event.threshold_value,
        unit_code=event.unit_code,
        first_seen_at=event.first_seen_at,
        last_seen_at=event.last_seen_at,
        resolved_at=event.resolved_at,
        acknowledged_at=event.acknowledged_at,
        acknowledged_by=event.acknowledged_by,
        evidence_start_at=event.evidence_start_at,
        evidence_end_at=event.evidence_end_at,
    )


def list_events(
    db: Session,
    severity: str | None = None,
    state: str | None = None,
    slug: str | None = None,
    group: str | None = None,
    limit: int = 200,
) -> list[AlarmEventDto]:
    query = db.query(AlarmEvent)
    if severity and severity != "all":
        query = query.filter(AlarmEvent.severity == severity)
    if state and state != "all":
        query = query.filter(AlarmEvent.state == state)
    if slug:
        query = query.filter(AlarmEvent.slug == slug)
    events = query.order_by(AlarmEvent.first_seen_at.desc()).limit(limit).all()

    devices = {d.device_id: d for d in db.query(PanelDevice).all()}
    rows = [_to_dto(e, devices[e.device_id]) for e in events if e.device_id in devices]
    if group:
        rows = [r for r in rows if r.area_group == group]
    return rows


def find_event(db: Session, event_code: str) -> tuple[AlarmEvent, PanelDevice] | None:
    event = (
        db.query(AlarmEvent).filter(AlarmEvent.event_code == event_code).one_or_none()
    )
    if event is None:
        return None
    device = (
        db.query(PanelDevice)
        .filter(PanelDevice.device_id == event.device_id)
        .one_or_none()
    )
    if device is None:
        return None
    return event, device


def acknowledge(db: Session, event_code: str, username: str) -> AlarmEventDto | None:
    found = find_event(db, event_code)
    if found is None:
        return None
    event, device = found
    if event.state == "resolved":
        return _to_dto(event, device)
    event.state = "acknowledged"
    event.acknowledged_at = timeutil.now_utc()
    event.acknowledged_by = username
    db.commit()
    db.refresh(event)
    return _to_dto(event, device)


def resolve(
    db: Session, event_code: str, username: str, reason: str
) -> AlarmEventDto | None:
    found = find_event(db, event_code)
    if found is None:
        return None
    event, device = found
    now = timeutil.now_utc()
    event.state = "resolved"
    event.resolved_at = now
    event.acknowledged_at = event.acknowledged_at or now
    event.acknowledged_by = event.acknowledged_by or username
    event.resolve_reason = reason
    db.commit()
    db.refresh(event)
    return _to_dto(event, device)
