"""Signed ingest bridge and the read-only AHU peer status for the banner."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import CurrentUser, current_user
from app.core.internal_auth import configured, sign, verify
from app.db.session import get_db
from app.services import timeutil

router = APIRouter(tags=["internal"])


def _unknown_ahu(reason: str) -> dict[str, Any]:
    return {
        "state": "UNKNOWN",
        "last_data_at": None,
        "age_seconds": None,
        "scraper_alert": "UNKNOWN",
        "phase": "UNKNOWN",
        "error": reason,
    }


def _iso(value: Any) -> str | None:
    utc = timeutil.as_utc(value)
    return utc.isoformat(timespec="seconds").replace("+00:00", "Z") if utc else None


def _ingest_snapshot(db: Session) -> dict[str, Any]:
    """Build the ingest snapshot from raw DB-local timestamps."""
    last_power = db.execute(text("SELECT max(times) FROM public.power_meter")).scalar()
    last_vgn = db.execute(text("SELECT max(times) FROM public.safety")).scalar()
    raw_values = [v for v in (last_power, last_vgn) if v is not None]
    # age_seconds() expects the naive DB-local value; as_utc() is only for output.
    last_raw = max(raw_values) if raw_values else None
    values = [_iso(v) for v in raw_values]
    last = max(values) if values else None
    return {
        "generated_at": _iso(timeutil.now_utc()),
        "last_data_at": last,
        "age_seconds": timeutil.age_seconds(last_raw) if last_raw else None,
        "sources": {
            "power_meter": {
                "last_data_at": _iso(last_power),
                "age_seconds": timeutil.age_seconds(last_power),
            },
            "safety": {
                "last_data_at": _iso(last_vgn),
                "age_seconds": timeutil.age_seconds(last_vgn),
            },
        },
    }


@router.get("/internal/ingest")
async def internal_ingest(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Signed, read-only acquisition age for the AHU coordinator."""
    body = await request.body()
    if not verify(request.headers, request.method, request.url.path, body):
        raise HTTPException(status_code=401, detail="Invalid bridge token")
    return _ingest_snapshot(db)


@router.get("/internal/scraper_state")
async def internal_scraper_state(request: Request) -> dict[str, Any]:
    """Signed process state from the dashboard's state file, without serial probing."""
    body = await request.body()
    if not verify(request.headers, request.method, request.url.path, body):
        raise HTTPException(status_code=401, detail="Invalid bridge token")
    path = Path(__file__).resolve().parents[6] / "Scripting" / ".scraper.state.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "idle", "running": False, "pid": None, "intervalSeconds": None}
    return {
        "state": data.get("state", "idle"),
        "running": bool(data.get("state") == "running"),
        "pid": data.get("pid"),
        "intervalSeconds": data.get("intervalSeconds"),
        "serialPort": data.get("serialPort"),
    }


@router.get("/peer/ahu")
def ahu_peer(_user: CurrentUser = Depends(current_user)) -> dict[str, Any]:
    """AHU collector state for the kWh banner; never exposes a secret."""
    if not configured():
        return _unknown_ahu("Bridge token is not configured")
    url = f"{settings.ahu_api_url.rstrip('/')}/api/v1/internal/ingest"
    path = urllib.parse.urlsplit(url).path
    headers = {"Accept": "application/json"}
    signed = sign("GET", path)
    if signed:
        headers.update(signed)
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            payload = json.loads(response.read() or b"{}")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError):
        return _unknown_ahu("AHU API is unreachable")
    if not isinstance(payload, dict):
        return _unknown_ahu("AHU API returned an invalid response")
    return {
        "state": payload.get("state", "UNKNOWN"),
        "last_data_at": payload.get("last_data_at"),
        "age_seconds": payload.get("age_seconds"),
        "scraper_alert": payload.get("scraper_alert", "UNKNOWN"),
        "phase": payload.get("phase", "UNKNOWN"),
        "error": None,
    }
