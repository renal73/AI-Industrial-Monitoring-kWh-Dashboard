"""Health endpoints (ARCH §14.1). `/components` is Admin-only."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, admin
from app.core.config import settings
from app.db.session import get_db
from app.services import timeutil

router = APIRouter(tags=["health"])


@router.get("/health/live")
def live():
    """Process is up. No dependencies touched, so a proxy can poll it cheaply."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    """Required dependency (PostgreSQL) is reachable."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        return {"status": "degraded", "database": str(exc)}
    return {"status": "ok", "database": "up"}


@router.get("/health/components")
def components(_user: CurrentUser = Depends(admin), db: Session = Depends(get_db)):
    """Protected detail for Administrators."""
    last_sample = db.execute(
        text("SELECT max(times) FROM public.power_meter")
    ).scalar()
    last_vgn = db.execute(text("SELECT max(times) FROM public.safety")).scalar()
    panels = db.execute(
        text("SELECT count(*) FROM public.panel_devices WHERE is_active")
    ).scalar()
    return {
        "database": "up",
        "panels_registered": int(panels or 0),
        "last_power_sample_utc": timeutil.as_utc(last_sample),
        "last_power_sample_age_seconds": timeutil.age_seconds(last_sample),
        "last_vgn_sample_utc": timeutil.as_utc(last_vgn),
        "last_vgn_sample_age_seconds": timeutil.age_seconds(last_vgn),
        "expected_interval_seconds": settings.expected_interval_seconds,
        "ingest_warning_seconds": settings.ingest_warn_seconds,
        "ingest_critical_seconds": settings.ingest_critical_seconds,
        "timezone": {"db": settings.db_timezone, "display": settings.display_timezone},
    }
