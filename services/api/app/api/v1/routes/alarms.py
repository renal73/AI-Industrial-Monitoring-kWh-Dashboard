"""Alarm list and lifecycle. Mutations require ADMIN or ENGINEERING (FR-002)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, current_user, operator
from app.db.session import get_db
from app.models import AuditLog
from app.schemas.monitoring import AckRequest, AlarmEvent, ResolveRequest
from app.services import alarms as alarm_service

router = APIRouter(tags=["alarms"])


@router.get("/alarms", response_model=list[AlarmEvent])
def list_alarms(
    severity: str | None = Query(None),
    state: str | None = Query(None),
    slug: str | None = Query(None),
    group: str | None = Query(None),
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[AlarmEvent]:
    return alarm_service.list_events(db, severity=severity, state=state, slug=slug, group=group)


@router.get("/alarms/{event_code}", response_model=AlarmEvent)
def get_alarm(
    event_code: str,
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> AlarmEvent:
    found = alarm_service.find_event(db, event_code)
    if found is None:
        raise HTTPException(status_code=404, detail=f"Unknown alarm: {event_code}")
    event, device = found
    return alarm_service._to_dto(event, device)  # noqa: SLF001 - single mapper


def _audit(db: Session, request: Request, user: CurrentUser, action: str, code: str,
           detail: dict | None = None) -> None:
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_username=user.username,
            action=action,
            resource_type="alarm_event",
            resource_id=code,
            detail_json=detail,
            source_ip=request.client.host if request.client else None,
        )
    )
    db.commit()


@router.post("/alarms/{event_code}/acknowledge", response_model=AlarmEvent)
def acknowledge(
    event_code: str,
    payload: AckRequest,
    request: Request,
    user: CurrentUser = Depends(operator),
    db: Session = Depends(get_db),
) -> AlarmEvent:
    """
    The body's `by` is ignored on purpose: acknowledgements are attributed to the
    authenticated session, and a mismatch is recorded in the audit trail.
    """
    result = alarm_service.acknowledge(db, event_code, user.username)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Unknown alarm: {event_code}")
    _audit(
        db,
        request,
        user,
        "alarm.acknowledge",
        event_code,
        {"client_claimed_by": payload.by, "recorded_as": user.username},
    )
    return result


@router.post("/alarms/{event_code}/resolve", response_model=AlarmEvent)
def resolve(
    event_code: str,
    payload: ResolveRequest,
    request: Request,
    user: CurrentUser = Depends(operator),
    db: Session = Depends(get_db),
) -> AlarmEvent:
    result = alarm_service.resolve(db, event_code, user.username, payload.reason.strip())
    if result is None:
        raise HTTPException(status_code=404, detail=f"Unknown alarm: {event_code}")
    _audit(db, request, user, "alarm.resolve", event_code, {"reason": payload.reason})
    return result
