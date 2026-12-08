"""
Neutral-to-ground analysis.

The threshold ladder and finding codes are identical to
`apps/web/lib/electrical.ts`, so API and mock provider cannot drift apart:
  normal < watch(15 V, info) < limit(20 V, warning) <= above_limit < critical(30 V).
Vgn comes from `safety` (device 22) only — no per-panel currents.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import NeutralGroundPolicy, PanelDevice
from app.repositories import telemetry
from app.schemas.monitoring import (
    NeutralGroundFinding,
    NeutralGroundPoint,
    NeutralGroundSeries,
    NeutralGroundSnapshot,
    NeutralGroundSource,
)
from app.services import timeutil

SOURCE_SLUG = "neutral-ground"


def _round(value: float | None, digits: int = 1) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def level_of(vgn: float | None, policy: NeutralGroundPolicy) -> str:
    if vgn is None:
        return "no_data"
    if vgn >= policy.critical_volts:
        return "critical"
    if vgn >= policy.limit_volts:
        return "above_limit"
    if vgn >= policy.watch_volts:
        return "watch"
    return "normal"


def policy_row(db: Session) -> NeutralGroundPolicy:
    row = db.query(NeutralGroundPolicy).order_by(NeutralGroundPolicy.id).first()
    if row is None:  # defensive: the seed should always exist
        row = NeutralGroundPolicy(
            version=1,
            limit_volts=20,
            watch_volts=15,
            critical_volts=30,
            hysteresis_volts=1,
            debounce_samples=2,
            source_device_id=22,
            notify_roles="ADMIN,ENGINEERING",
        )
    return row


def _findings(
    vgn: float | None, level: str, policy: NeutralGroundPolicy,
    source_age: int,
) -> list[NeutralGroundFinding]:
    out: list[NeutralGroundFinding] = []
    if vgn is None:
        out.append(NeutralGroundFinding(code="VNG-NO-DATA", severity="warning"))
    elif level == "critical":
        out.append(
            NeutralGroundFinding(
                code="VNG-CRITICAL",
                severity="critical",
                values={
                    "vgn": _round(vgn),
                    "limit": policy.limit_volts,
                    "exceed_by": _round(vgn - policy.limit_volts),
                },
            )
        )
    elif level == "above_limit":
        out.append(
            NeutralGroundFinding(
                code="VNG-ABOVE-LIMIT",
                severity="warning",
                values={
                    "vgn": _round(vgn),
                    "limit": policy.limit_volts,
                    "exceed_by": _round(vgn - policy.limit_volts),
                },
            )
        )
    elif level == "watch":
        out.append(
            NeutralGroundFinding(
                code="VNG-WATCH",
                severity="info",
                values={"vgn": _round(vgn), "limit": policy.limit_volts},
            )
        )

    if source_age > policy.debounce_samples * 300:
        out.append(
            NeutralGroundFinding(
                code="VNG-SOURCE-STALE",
                severity="warning",
                values={"age_seconds": float(source_age)},
            )
        )

    return out


def build_snapshot(db: Session, device: PanelDevice) -> NeutralGroundSnapshot:
    policy = policy_row(db)
    vgn_row = telemetry.latest_vgn(db, policy.source_device_id)
    vgn_value, vgn_time = vgn_row if vgn_row else (None, None)
    source_age = timeutil.age_seconds(vgn_time) if vgn_time else 10**9

    level = level_of(vgn_value, policy)

    source_panel = (
        db.query(PanelDevice)
        .filter(PanelDevice.device_id == policy.source_device_id)
        .one_or_none()
    )

    return NeutralGroundSnapshot(
        slug=device.slug,
        vgn=_round(vgn_value),
        level=level,  # type: ignore[arg-type]
        limit_v=policy.limit_volts,
        critical_v=policy.critical_volts,
        watch_v=policy.watch_volts,
        exceed_by_v=(
            _round(vgn_value - policy.limit_volts)
            if vgn_value is not None and level in ("above_limit", "critical")
            else None
        ),
        source=NeutralGroundSource(
            slug=source_panel.slug if source_panel else SOURCE_SLUG,
            display_name=source_panel.display_name if source_panel else "Neutral Ground",
            device_id=policy.source_device_id,
        ),
        source_last_seen_at=timeutil.as_utc(vgn_time) or timeutil.now_utc(),
        source_age_seconds=min(source_age, 10**9),
        findings=_findings(vgn_value, level, policy, source_age),
        notify_roles=[r.strip() for r in policy.notify_roles.split(",") if r.strip()],  # type: ignore[misc]
        policy_version=policy.version,
        unit_verified=False,
        generated_at=timeutil.now_utc(),
    )


def build_series(
    db: Session,
    device: PanelDevice,
    from_local: datetime,
    to_local: datetime,
    max_points: int = 2000,
    forecast_hours: float = 4.0,
) -> NeutralGroundSeries:
    from app.services import forecast as forecast_svc
    from app.services import forecast_ml as forecast_ml_svc
    from app.schemas.monitoring import NeutralGroundForecastPoint

    policy = policy_row(db)
    rows = telemetry.vgn_history(
        db, policy.source_device_id, from_local, to_local, max_points=max_points
    )
    points = [
        NeutralGroundPoint(
            t=timeutil.as_utc(bucket) or timeutil.now_utc(),
            vgn=None if vgn is None else round(float(vgn), 2),
        )
        for bucket, vgn in rows
    ]
    hist_pairs = [(b, v) for b, v in rows if b is not None]
    fc_rows = (
        forecast_ml_svc.forecast_points_ml(hist_pairs, metric="Vgn", horizon_hours=forecast_hours)
        if forecast_hours > 0
        else []
    )
    fc_model = forecast_ml_svc.FORECAST_MODEL if fc_rows else None
    if forecast_hours > 0 and not fc_rows:
        fc_rows = forecast_svc.forecast_points(hist_pairs, metric="Vgn", horizon_hours=forecast_hours)
        fc_model = forecast_svc.FORECAST_MODEL if fc_rows else None
    return NeutralGroundSeries.model_validate(
        {
            "slug": device.slug,
            "from": timeutil.as_utc(from_local) or timeutil.now_utc(),
            "to": timeutil.as_utc(to_local) or timeutil.now_utc(),
            "limit_v": policy.limit_volts,
            "watch_v": policy.watch_volts,
            "critical_v": policy.critical_volts,
            "points": points,
            "unit_verified": False,
            "forecast": [
                NeutralGroundForecastPoint(
                    t=timeutil.as_utc(t) or timeutil.now_utc(),
                    y_hat=y,
                    y_lo=lo,
                    y_hi=hi,
                )
                for t, y, lo, hi in fc_rows
            ],
            "forecast_from": timeutil.as_utc(fc_rows[0][0]) if fc_rows else None,
            "forecast_hours": forecast_hours if fc_rows else 0.0,
            "forecast_model": fc_model,
        }
    )

