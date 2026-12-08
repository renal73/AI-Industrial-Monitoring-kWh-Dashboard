"""
Parameterised queries against the acquisition-owned tables.

Nothing here writes: `power_meter` and `safety` are read-only for the API
(ARCH Â§12). Columns are lower-case in the live schema, so a whitelist maps the
frontend's `Vrn`/`Ptot` names onto the real columns.
"""
from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings


def _db_tz() -> str:
    """Database wall-clock zone for bucketing (Jakarta by default)."""
    try:
        return settings.db_timezone or "Asia/Jakarta"
    except Exception:
        return "Asia/Jakarta"

# Frontend metric name -> (column, unit) for history requests.
METRIC_COLUMNS: dict[str, tuple[str, str]] = {
    "Vrn": ("vrn", "V"),
    "Vsn": ("vsn", "V"),
    "Vtn": ("vtn", "V"),
    "Vrs": ("vrs", "V"),
    "Vst": ("vst", "V"),
    "Vtr": ("vtr", "V"),
    "Vavg": ("vavg", "V"),
    "Irn": ("irn", "A"),
    "Isn": ("isn", "A"),
    "Itn": ("itn", "A"),
    "Inet": ("inet", "A"),
    "Ignd": ("ignd", "A"),
    "Iavg": ("iavg", "A"),
    "PFavg": ("pfavg", ""),
    "PFr": ("pfr", ""),
    "PFs": ("pfs", ""),
    "PFt": ("pft", ""),
    "PFtot": ("pftot", ""),
    "Frequency": ("frequency", "Hz"),
    "Pr": ("pr", "kW"),
    "Ps": ("ps", "kW"),
    "Pt": ("pt", "kW"),
    "Ptot": ("ptot", "kW"),
    "Sr": ("sr", "kVA"),
    "Ss": ("ss", "kVA"),
    "St": ("st", "kVA"),
    "Stot": ("stot", "kVA"),
    "Qr": ("qr", "kVAr"),
    "Qs": ("qs", "kVAr"),
    "Qt": ("qt", "kVAr"),
    "Qtot": ("qtot", "kVAr"),
    "kWh": ("kwh", "kWh"),
    "kVAh": ("kvah", "kVAh"),
    "kVARh": ("kvarh", "kVARh"),
    "thd": ("thd", "%"),
}

READING_KEYS = list(METRIC_COLUMNS)


def _clean(value: Any) -> Any:
    """
    Postgres `real`/`double precision` can hold NaN/Infinity, which is valid SQL
    but not valid JSON. Treat those as "not reported" (None) so the dashboard
    shows N/A instead of crashing the response (PRD Â§7.3).
    """
    if value is None:
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def latest_reading(
    db: Session, source_key: str
) -> tuple[dict[str, Any], datetime] | None:
    """Newest sample for one meter, mapped onto the frontend's field names."""
    cols = ", ".join(c for c, _ in METRIC_COLUMNS.values())
    row = (
        db.execute(
            text(
                f"SELECT times, {cols} FROM public.power_meter "
                "WHERE device_id = :key ORDER BY times DESC LIMIT 1"
            ),
            {"key": source_key},
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    values = {name: _clean(row[col]) for name, (col, _) in METRIC_COLUMNS.items()}
    values["Vgn"] = None  # only the dedicated meter reports Vgn
    return values, row["times"]


def latest_vgn(db: Session, device_id: int) -> tuple[float, datetime] | None:
    row = db.execute(
        text(
            "SELECT vgn, times FROM public.safety "
            "WHERE device_id = :dev ORDER BY times DESC LIMIT 1"
        ),
        {"dev": device_id},
    ).first()
    if row is None:
        return None
    value = _clean(float(row[0]))
    if value is None:
        return None
    return value, row[1]


def latest_kwh(db: Session, source_key: str, at_or_before: datetime | None = None):
    """Counter value at (or before) a moment â€” the basis of a period delta."""
    sql = "SELECT kwh, times FROM public.power_meter WHERE device_id = :key"
    params: dict[str, Any] = {"key": source_key}
    if at_or_before is not None:
        sql += " AND times <= :limit"
        params["limit"] = at_or_before
    sql += " ORDER BY times DESC LIMIT 1"
    return db.execute(text(sql), params).first()


def first_after(db: Session, source_key: str, moment: datetime):
    """First sample at or after a moment â€” used when a period start has no row."""
    return db.execute(
        text(
            "SELECT kwh, times FROM public.power_meter "
            "WHERE device_id = :key AND times >= :moment ORDER BY times ASC LIMIT 1"
        ),
        {"key": source_key, "moment": moment},
    ).first()


def safe_float(value: Any) -> float | None:
    """Public helper: NaN/Infinity from the DB become None (see `_clean`)."""
    return _clean(float(value)) if value is not None else None


def count_rows(
    db: Session,
    table: str,
    source_key: str | None,
    from_local: datetime | None,
    to_local: datetime | None,
) -> int:
    """Row count for a window; used by the export size estimate."""
    if table not in {"power_meter", "safety"}:
        raise ValueError(f"unknown table {table}")
    sql = f"SELECT count(*) FROM public.{table} WHERE 1 = 1"
    params: dict[str, Any] = {}
    if source_key is not None:
        sql += " AND device_id = :key"
        params["key"] = source_key
    if from_local is not None:
        sql += " AND times >= :frm"
        params["frm"] = from_local
    if to_local is not None:
        sql += " AND times <= :to"
        params["to"] = to_local
    return int(db.execute(text(sql), params).scalar_one())


def history(
    db: Session,
    source_key: str,
    metric: str,
    from_local: datetime,
    to_local: datetime,
    max_points: int = 240,
) -> list[tuple[datetime, float | None]]:
    """
    Series for one metric, downsampled server-side.

    The bucket width is chosen so at most `max_points` rows come back; AVG keeps
    the trend shape without shipping a million rows to the browser.

    Timezone note (fixes the -7 h chart shift): `times` is
    `timestamp without time zone` holding Jakarta wall-clock. The old
    `extract(epoch FROM times)` + `to_timestamp(...)::timestamp` pipeline
    interpreted the wall-clock in the *server* TimeZone (UTC on this host),
    so every bucket came back 7 h early and `as_utc()` then labelled UTC
    wall-clock as Jakarta. Bucketing now pins the zone explicitly:
    `times AT TIME ZONE :tz` reads the naive value as Jakarta, and the final
    `AT TIME ZONE :tz` converts the bucket back to naive Jakarta wall-clock
    for `timeutil.as_utc()`.
    """
    if metric not in METRIC_COLUMNS:
        raise ValueError(f"metric {metric!r} is not exposed")
    column, _unit = METRIC_COLUMNS[metric]

    span = max(1.0, (to_local - from_local).total_seconds())
    # A 1-year window holds ~700k rows; cap the span so a typo or a forged
    # query cannot ask the DB to bucket a decade into one response.
    if span > 400 * 24 * 3600:
        raise ValueError("span longer than 400 days is not supported")
    step = max(45, int(span / max_points))
    tz = _db_tz()

    rows = db.execute(
        text(
            f"""
            SELECT ((to_timestamp(
                       floor(extract(epoch FROM times AT TIME ZONE :tz) / :step) * :step
                   )) AT TIME ZONE :tz)::timestamp AS bucket,
                   avg({column})::float8 AS value
              FROM public.power_meter
             WHERE device_id = :key
               AND times >= :frm
               AND times <= :to
             GROUP BY bucket
             ORDER BY bucket ASC
            """
        ),
        {"key": source_key, "frm": from_local, "to": to_local, "step": step, "tz": tz},
    ).all()
    return [(r[0], safe_float(r[1])) for r in rows]


def vgn_history(
    db: Session,
    device_id: int,
    from_local: datetime,
    to_local: datetime,
    max_points: int = 2000,
) -> list[tuple[datetime, float | None]]:
    """Vgn-only series from `safety` (device 22). Same Jakarta-pinned bucketing
    as `history` so the neutral-ground chart shares the corrected clock."""
    span = max(1.0, (to_local - from_local).total_seconds())
    # Same 400-day guard as `history` (the safety table is small, but the
    # rule keeps both series endpoints consistent).
    if span > 400 * 24 * 3600:
        raise ValueError("span longer than 400 days is not supported")
    step = max(45, int(span / max_points))
    tz = _db_tz()
    rows = db.execute(
        text(
            """
            SELECT ((to_timestamp(floor(extract(epoch FROM times AT TIME ZONE :tz) / :step) * :step))
                           AT TIME ZONE :tz)::timestamp AS bucket,
                       avg(vgn)::float8 AS vgn
                  FROM public.safety
                 WHERE device_id = :dev AND times >= :frm AND times <= :to
                 GROUP BY bucket
                 ORDER BY bucket ASC
            """
        ),
        {
            "dev": device_id,
            "frm": from_local,
            "to": to_local,
            "step": step,
            "tz": tz,
        },
    ).all()
    return [(r[0], safe_float(r[1])) for r in rows]
