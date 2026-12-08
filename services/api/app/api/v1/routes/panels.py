"""
Read endpoints the Next.js client already calls (lib/api/client.ts).

Auth is enforced with the session cookie; role checks for mutations live in the
alarm routes. `null` values pass straight through (PRD §7.3).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, current_user
from app.db.session import get_db
from app.repositories import telemetry
from app.schemas.monitoring import NeutralGroundSeries, NeutralGroundSnapshot
from app.schemas.panels import HistorySeries, HistoryPoint, OverviewDto, PanelSummary
from app.services import neutral_ground, overview, panels as panel_service
from app.services import timeutil

router = APIRouter(tags=["panels"])


@router.get("/overview", response_model=OverviewDto)
def get_overview(
    _user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)
) -> OverviewDto:
    return overview.build_overview(db)


@router.get("/panels", response_model=list[PanelSummary])
def get_panels(
    _user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[PanelSummary]:
    return panel_service.all_summaries(db)


def _device_or_404(db: Session, slug: str):
    device = panel_service.panel_by_slug(db, slug)
    if device is None:
        raise HTTPException(status_code=404, detail=f"Unknown panel slug: {slug}")
    return device


@router.get("/panels/{slug}", response_model=PanelSummary)
def get_panel(
    slug: str,
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> PanelSummary:
    return panel_service.summary_for(db, _device_or_404(db, slug))


@router.get("/panels/{slug}/history", response_model=HistorySeries)
def get_history(
    slug: str,
    metric: str = Query(..., max_length=40),
    from_: datetime = Query(..., alias="from"),
    to: datetime = Query(...),
    forecast_hours: float = Query(4.0, ge=0.0, le=12.0),
    max_points: int = Query(240, ge=24, le=2000),
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> HistorySeries:
    if max_points > 2000 or forecast_hours > 12:
        raise HTTPException(
            status_code=422,
            detail="max_points must be <= 2000 and forecast_hours <= 12 "
            "(hint: the dashboard once swapped these two query params)",
        )
    from app.services import forecast as forecast_svc
    from app.services import forecast_ml as forecast_ml_svc
    from app.schemas.panels import ForecastPoint

    device = _device_or_404(db, slug)
    if metric not in telemetry.METRIC_COLUMNS:
        raise HTTPException(status_code=400, detail=f"Metric {metric!r} is not exposed")
    if to <= from_:
        raise HTTPException(status_code=400, detail="`to` must be after `from`")

    from_local = timeutil.to_db_local(from_)
    to_local = timeutil.to_db_local(to)
    try:
        rows = telemetry.history(db, device.source_key, metric, from_local, to_local, max_points=max_points)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    unit = telemetry.METRIC_COLUMNS[metric][1]

    fc_rows = (
        forecast_ml_svc.forecast_points_ml(rows, metric=metric, horizon_hours=forecast_hours)
        if forecast_hours > 0
        else []
    )
    fc_model = forecast_ml_svc.FORECAST_MODEL if fc_rows else None
    if forecast_hours > 0 and not fc_rows:
        # ML needs >= 24 training points; fall back to the damped trend.
        fc_rows = forecast_svc.forecast_points(rows, metric=metric, horizon_hours=forecast_hours)
        fc_model = forecast_svc.FORECAST_MODEL if fc_rows else None

    return HistorySeries.model_validate(
        {
            "slug": device.slug,
            "metric": metric,
            "unit": unit,
            "from": timeutil.as_utc(from_local),
            "to": timeutil.as_utc(to_local),
            "points": [
                HistoryPoint(t=timeutil.as_utc(t), v=v) for t, v in rows if t is not None
            ],
            "unit_verified": False,
            "forecast": [
                ForecastPoint(
                    t=timeutil.as_utc(t), y_hat=y, y_lo=lo, y_hi=hi
                )
                for t, y, lo, hi in fc_rows
            ],
            "forecast_from": timeutil.as_utc(fc_rows[0][0]) if fc_rows else None,
            "forecast_hours": forecast_hours if fc_rows else 0.0,
            "forecast_model": fc_model,
        }
    )


@router.get("/panels/{slug}/neutral-ground", response_model=NeutralGroundSnapshot)
def get_neutral_ground(
    slug: str,
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> NeutralGroundSnapshot:
    device = _device_or_404(db, slug)
    if device.slug != "neutral-ground":
        raise HTTPException(
            status_code=404,
            detail="Neutral-ground voltage is only available on the neutral-ground panel",
        )
    return neutral_ground.build_snapshot(db, device)


@router.get("/panels/{slug}/neutral-ground/history", response_model=NeutralGroundSeries)
def get_neutral_ground_history(
    slug: str,
    from_: datetime = Query(..., alias="from"),
    to: datetime = Query(...),
    max_points: int = Query(2000, ge=24, le=2000),
    forecast_hours: float = Query(4.0, ge=0.0, le=12.0),
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> NeutralGroundSeries:
    device = _device_or_404(db, slug)
    if device.slug != "neutral-ground":
        raise HTTPException(
            status_code=404,
            detail="Neutral-ground voltage is only available on the neutral-ground panel",
        )
    if to <= from_:
        raise HTTPException(status_code=400, detail="`to` must be after `from`")
    try:
        return neutral_ground.build_series(
            db, device, timeutil.to_db_local(from_), timeutil.to_db_local(to),
            max_points=max_points, forecast_hours=forecast_hours,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/panels/{slug}/quality")
def get_panel_quality(
    slug: str,
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Derived quality indicators for one panel (PRD §7.5)."""
    from app.services import power_quality

    device = _device_or_404(db, slug)
    for row in power_quality.quality_rows(db):
        if row.slug == device.slug:
            return row
    raise HTTPException(status_code=404, detail="No quality data for this panel")


@router.get("/panels/{slug}/alarms")
def get_panel_alarms(
    slug: str,
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
):
    from app.services import alarms as alarm_service

    _device_or_404(db, slug)
    return alarm_service.list_events(db, slug=slug)


@router.get("/analytics/energy")
def get_energy(
    days: int = Query(7, ge=1, le=365),
    _user: CurrentUser = Depends(current_user),
    db: Session = Depends(get_db),
):
    from app.services import energy

    return energy.energy_summary(db, days)


@router.get("/analytics/power-quality")
def get_power_quality(
    _user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)
):
    from app.services import power_quality

    return power_quality.quality_rows(db)
