"""Admin threshold CRUD — alarm_rules setpoints (ARCH 7.5).

ADMIN only. Edit warning/critical/debounce/hysteresis/enabled.
Metric identity (rule_code/metric/operator/unit) is immutable so the
evaluator (`alarm_eval`, `ingest_watch`) never breaks. Every edit bumps
`version` (stamped onto events) and writes an audit log.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, admin
from app.db.session import get_db
from app.models import AlarmRule, AuditLog

router = APIRouter(prefix="/admin/alarm-rules", tags=["admin:rules"])


class RuleOut(BaseModel):
    rule_code: str
    metric_code: str
    metric_source: str
    operator: str
    warning_value: float | None
    critical_value: float | None
    unit_code: str
    debounce_samples: int
    hysteresis: float
    is_enabled: bool
    version: int


class RuleUpdate(BaseModel):
    warning_value: float | None = Field(default=None)
    critical_value: float | None = Field(default=None)
    debounce_samples: int | None = Field(default=None, ge=1, le=60)
    hysteresis: float | None = Field(default=None, ge=0)
    is_enabled: bool | None = None


def _dto(r: AlarmRule) -> dict:
    return {
        "rule_code": r.rule_code,
        "metric_code": r.metric_code,
        "metric_source": r.metric_source,
        "operator": r.operator,
        "warning_value": r.warning_value,
        "critical_value": r.critical_value,
        "unit_code": r.unit_code,
        "debounce_samples": r.debounce_samples,
        "hysteresis": r.hysteresis,
        "is_enabled": bool(r.is_enabled),
        "version": r.version,
    }


def _check(op: str, w: float | None, c: float | None) -> str | None:
    if w is None:
        return "warning_value required"
    if c is not None:
        if op in (">", ">=") and not w < c:
            return "warning must be < critical for '>' operator"
        if op in ("<", "<=", "!=") and not w > c:
            return "warning must be > critical for '<' / '!=' operator"
    return None


def _audit(db: Session, req: Request, user: CurrentUser, code: str, detail: dict) -> None:
    db.add(AuditLog(
        actor_user_id=user.id, actor_username=user.username,
        action="rule.update", resource_type="alarm_rule", resource_id=code,
        detail_json=detail, source_ip=req.client.host if req.client else None,
    ))
    db.commit()


@router.get("", response_model=list[RuleOut])
def list_rules(_u: CurrentUser = Depends(admin), db: Session = Depends(get_db)):
    return [_dto(r) for r in db.query(AlarmRule).order_by(AlarmRule.rule_code.asc()).all()]


@router.patch("/{rule_code}", response_model=RuleOut)
def update_rule(
    rule_code: str, payload: RuleUpdate, request: Request,
    user: CurrentUser = Depends(admin), db: Session = Depends(get_db),
):
    rule = db.query(AlarmRule).filter(AlarmRule.rule_code == rule_code).one_or_none()
    if rule is None:
        raise HTTPException(status_code=404, detail=f"Unknown rule: {rule_code}")
    w = payload.warning_value if payload.warning_value is not None else rule.warning_value
    c = payload.critical_value if payload.critical_value is not None else rule.critical_value
    err = _check(rule.operator, w, c)
    if err:
        raise HTTPException(status_code=400, detail=err)
    changes: dict = {}
    if payload.warning_value is not None and payload.warning_value != rule.warning_value:
        changes["warning"] = {"from": rule.warning_value, "to": payload.warning_value}
        rule.warning_value = payload.warning_value
    if payload.critical_value is not None and payload.critical_value != rule.critical_value:
        changes["critical"] = {"from": rule.critical_value, "to": payload.critical_value}
        rule.critical_value = payload.critical_value
    if payload.debounce_samples is not None and payload.debounce_samples != rule.debounce_samples:
        changes["debounce"] = {"from": rule.debounce_samples, "to": payload.debounce_samples}
        rule.debounce_samples = payload.debounce_samples
    if payload.hysteresis is not None and payload.hysteresis != rule.hysteresis:
        changes["hysteresis"] = {"from": rule.hysteresis, "to": payload.hysteresis}
        rule.hysteresis = payload.hysteresis
    if payload.is_enabled is not None and bool(payload.is_enabled) != bool(rule.is_enabled):
        changes["is_enabled"] = {"from": bool(rule.is_enabled), "to": bool(payload.is_enabled)}
        rule.is_enabled = bool(payload.is_enabled)
    if not changes:
        return _dto(rule)
    rule.version = int(rule.version or 0) + 1
    db.commit()
    db.refresh(rule)
    _audit(db, request, user, rule.rule_code, {"version": rule.version, **changes})
    return _dto(rule)
