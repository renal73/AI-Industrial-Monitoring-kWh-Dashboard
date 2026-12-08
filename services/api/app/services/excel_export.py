"""
Excel export with a user-chosen time range.

Written with `openpyxl` in `write_only` mode so a 1M-row export does not exhaust
peak memory. Excel caps a sheet at 1,048,576 rows, so raw telemetry is split across
`power_meter_1`, `power_meter_2`, … and the split is recorded in the manifest.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

from openpyxl import Workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories import telemetry
from app.services import timeutil
from app.services.backup import sha256_of

EXCEL_MAX_ROWS = 1_048_576
HEADER_ROWS = 1
RAW_BATCH = 20_000

DATASETS = {
    "power_meter": "Raw telemetry (power_meter)",
    "safety": "Neutral-to-ground voltage (safety)",
    "alarms": "Alarm events",
    "energy": "Energy summary",
    "quality": "Power quality",
}

COLUMNS = ["id", "device_id", "times", "vrn", "vsn", "vtn", "irn", "isn", "itn",
           "inet", "ignd", "vrs", "vst", "vtr", "vavg", "iavg", "pfavg", "frequency",
           "pr", "ps", "pt", "ptot", "sr", "ss", "st", "stot", "qr", "qs", "qt",
           "qtot", "pfr", "pfs", "pft", "pftot", "kwh", "kvah", "kvarh", "thd"]
RAW_COLUMNS = ["id", "device_id", "times"] + [
    c for c in COLUMNS if c not in {"id", "device_id", "times"}
]


def estimate(
    db: Session,
    range_from: datetime,
    range_to: datetime,
    datasets: list[str],
    device_ids: list[int] | None,
    resolution: str,
) -> dict[str, Any]:
    """Row estimate shown before the export so nobody waits for 1M rows blindly."""
    from_local = timeutil.to_db_local(range_from)
    to_local = timeutil.to_db_local(range_to)
    keys = _source_keys(db, device_ids)

    rows = 0
    detail: dict[str, int] = {}
    if "power_meter" in datasets:
        per = sum(
            telemetry.count_rows(db, "power_meter", k, from_local, to_local) for k in keys
        )
        if resolution != "raw":
            per = per // (48 if resolution == "hourly" else 1152) or 1
        detail["power_meter"] = per
        rows += per
    if "safety" in datasets:
        per = telemetry.count_rows(db, "safety", None, from_local, to_local)
        if resolution != "raw":
            per = per // (48 if resolution == "hourly" else 1152) or 1
        detail["safety"] = per
        rows += per

    return {
        "rows": rows,
        "detail": detail,
        "sheets_expected": max(1, -(-rows // (EXCEL_MAX_ROWS - HEADER_ROWS))),
        "needs_confirmation": rows > settings.export_confirm_rows,
        "over_hard_limit": rows > settings.export_max_rows,
        "export_directory": str(settings.export_path),
        "free_bytes": _free_bytes(),
    }


def _free_bytes() -> int | None:
    import shutil

    try:
        target = settings.export_path
        return shutil.disk_usage(target.drive + "\\").free if target.drive else None
    except OSError:
        return None


def _source_keys(db: Session, device_ids: list[int] | None) -> list[str]:
    sql = "SELECT source_key FROM public.panel_devices WHERE is_active"
    params: dict[str, Any] = {}
    if device_ids:
        sql += " AND device_id = ANY(:ids)"
        params["ids"] = device_ids
    return [r[0] for r in db.execute(text(sql), params).all()]


def _iter_power_meter(
    db: Session, keys: list[str], from_local: datetime, to_local: datetime,
    resolution: str,
) -> Iterator[tuple]:
    if resolution == "raw":
        sql = (
            f"SELECT {', '.join(RAW_COLUMNS)} FROM public.power_meter "
            "WHERE device_id = ANY(:keys) AND times >= :frm AND times <= :to "
            "ORDER BY device_id, times"
        )
        result = db.execute(
            text(sql), {"keys": keys, "frm": from_local, "to": to_local}
        ).yield_per(RAW_BATCH)
        for row in result:
            yield tuple(_jsonable(v) for v in row)
        return

    bucket = "hour" if resolution == "hourly" else "day"
    sql = f"""
        SELECT device_id,
               date_trunc('{bucket}', times) AS period,
               count(*) AS samples,
               avg(vrn), avg(vsn), avg(vtn),
               avg(irn), avg(isn), avg(itn), avg(inet), avg(ignd),
               avg(pfavg), avg(frequency),
               avg(ptot), avg(qtot), avg(stot),
               min(kwh), max(kwh), min(kvah), max(kvah), min(kvarh), max(kvarh),
               avg(thd)
          FROM public.power_meter
         WHERE device_id = ANY(:keys) AND times >= :frm AND times <= :to
         GROUP BY device_id, period
         ORDER BY device_id, period
    """
    for row in db.execute(
        text(sql), {"keys": keys, "frm": from_local, "to": to_local}
    ).yield_per(RAW_BATCH):
        yield tuple(_jsonable(v) for v in row)


def _iter_safety(
    db: Session, from_local: datetime, to_local: datetime, resolution: str
) -> Iterator[tuple]:
    if resolution == "raw":
        sql = (
            "SELECT id, device_id, times, vgn FROM public.safety "
            "WHERE times >= :frm AND times <= :to ORDER BY times"
        )
    else:
        bucket = "hour" if resolution == "hourly" else "day"
        sql = f"""
            SELECT device_id, date_trunc('{bucket}', times) AS period,
                   count(*) AS samples, avg(vgn), min(vgn), max(vgn)
              FROM public.safety
             WHERE times >= :frm AND times <= :to
             GROUP BY device_id, period
             ORDER BY period
        """
    for row in db.execute(
        text(sql), {"frm": from_local, "to": to_local}
    ).yield_per(RAW_BATCH):
        yield tuple(_jsonable(v) for v in row)


def _jsonable(value: Any) -> Any:
    """Excel cannot store tz-aware datetimes; NaN becomes an empty cell."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, float):
        return None if value != value else round(value, 4)
    return value


def _write_sheet(
    book: Workbook, title: str, header: list[str], rows: Iterable[tuple]
) -> int:
    sheet = book.create_sheet(title)
    sheet.append(header)
    count = 0
    for row in rows:
        sheet.append(list(row))
        count += 1
    return count


def _write_split_sheets(
    book: Workbook, base: str, header: list[str], rows: Iterable[tuple]
) -> tuple[list[str], int]:
    """
    Split rows across Excel-sized sheets; returns sheet names and total rows.

    `write_only` workbooks stream to disk, so a sheet must never be revisited after
    the next one is created — this helper appends strictly in order.
    """
    names: list[str] = []
    total = 0
    part = 1
    sheet = book.create_sheet(f"{base}_{part}")
    sheet.append(header)
    names.append(f"{base}_{part}")
    capacity = EXCEL_MAX_ROWS - HEADER_ROWS - 2  # leave a margin
    used = 0
    for row in rows:
        if used >= capacity:
            part += 1
            sheet = book.create_sheet(f"{base}_{part}")
            sheet.append(header)
            names.append(f"{base}_{part}")
            used = 0
        sheet.append(list(row))
        used += 1
        total += 1
    return names, total


def run_export(
    db: Session,
    job_code: str,
    range_from: datetime,
    range_to: datetime,
    datasets: list[str],
    device_ids: list[int] | None,
    resolution: str,
    requested_by: str | None,
) -> dict[str, Any]:
    """Build the workbook and return its manifest."""
    settings.export_path.mkdir(parents=True, exist_ok=True)
    from_local = timeutil.to_db_local(range_from)
    to_local = timeutil.to_db_local(range_to)
    keys = _source_keys(db, device_ids)

    book = Workbook(write_only=True)
    meta = book.create_sheet("metadata")
    meta.append(["field", "value"])
    meta.append(["generated_at_utc", datetime.now(timezone.utc).replace(tzinfo=None)])
    meta.append(["range_from_utc", range_from.astimezone(timezone.utc).replace(tzinfo=None)])
    meta.append(["range_to_utc", range_to.astimezone(timezone.utc).replace(tzinfo=None)])
    meta.append(["display_timezone", settings.display_timezone])
    meta.append(["resolution", resolution])
    meta.append(["datasets", ", ".join(datasets)])
    meta.append(["panels", ", ".join(keys) if device_ids else "all active panels"])
    meta.append(["requested_by", requested_by or "unknown"])
    meta.append(["note", "times are stored in local time; unit_verified=false"])

    sheets: dict[str, Any] = {}
    total = 0

    if "power_meter" in datasets:
        if resolution == "raw":
            names, rows = _write_split_sheets(
                book, "power_meter", RAW_COLUMNS,
                _iter_power_meter(db, keys, from_local, to_local, resolution),
            )
        else:
            header = ["device_id", "period", "samples", "avg_vrn", "avg_vsn", "avg_vtn",
                      "avg_irn", "avg_isn", "avg_itn", "avg_inet", "avg_ignd",
                      "avg_pfavg", "avg_frequency", "avg_ptot", "avg_qtot", "avg_stot",
                      "min_kwh", "max_kwh", "min_kvah", "max_kvah", "min_kvarh",
                      "max_kvarh", "avg_thd"]
            names, rows = _write_split_sheets(
                book, f"power_meter_{resolution}", header,
                _iter_power_meter(db, keys, from_local, to_local, resolution),
            )
        sheets["power_meter"] = {"sheets": names, "rows": rows}
        total += rows

    if "safety" in datasets:
        header = (
            ["id", "device_id", "times", "vgn"] if resolution == "raw"
            else ["device_id", "period", "samples", "avg_vgn", "min_vgn", "max_vgn"]
        )
        names, rows = _write_split_sheets(
            book, "safety", header,
            _iter_safety(db, from_local, to_local, resolution),
        )
        sheets["safety"] = {"sheets": names, "rows": rows}
        total += rows

    target = _target_path(job_code)
    book.save(str(target))

    manifest = {
        "kind": "export",
        "file": target.name,
        "size_bytes": target.stat().st_size,
        "sha256": sha256_of(target),
        "resolution": resolution,
        "datasets": datasets,
        "panels": keys if device_ids else "all",
        "rows": total,
        "sheets": sheets,
        "range_from": range_from.isoformat(),
        "range_to": range_to.isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    target.with_suffix(".json").write_text(
        json.dumps(manifest, indent=2, default=str), encoding="utf-8"
    )
    return manifest


def _target_path(job_code: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return settings.export_path / f"power_monitoring_export_{stamp}_{job_code}.xlsx"


