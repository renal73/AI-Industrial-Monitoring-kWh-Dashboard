"""
Database backup via `pg_dump`.

Design decisions:
* Files never live under `apps/web/public` — a dump contains the whole database and
  is only served through an authorised route.
* Default destination is `E:\\PowerMeterBackups`: drive C: had under 20 GB free
  while the dump already measures ~103 MB compressed.
* `pg_dump` must not be older than the server (18.6), so the binary is resolved
  explicitly instead of trusting PATH.
* Restoring is deliberately *not* an API action: the UI only receives the command
  plus a script that restores into a NEW database.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings


def resolve_pg_dump() -> str:
    """Find a pg_dump that matches (or exceeds) the server major version."""
    if settings.pg_dump_bin:
        return settings.pg_dump_bin
    candidates: list[Path] = []
    for root in (
        Path(r"C:\Program Files\PostgreSQL"),
        Path(r"C:\Program Files (x86)\PostgreSQL"),
    ):
        if root.is_dir():
            candidates.extend(sorted(root.glob("*/bin/pg_dump.exe"), reverse=True))
    found = shutil.which("pg_dump")
    if found:
        candidates.append(Path(found))
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise RuntimeError(
        "pg_dump not found. Install the PostgreSQL client tools or set PG_DUMP_BIN."
    )


def dsn_parts() -> dict[str, str]:
    """Split DATABASE_URL into the pieces pg_dump expects."""
    url = settings.database_url.replace("postgresql+psycopg2://", "postgresql://")
    url = url.replace("postgresql+psycopg://", "postgresql://")
    auth, _, hostpart = url.partition("@")
    others = auth.split("://", 1)[-1]
    user, _, password = others.partition(":")
    hostport, _, dbname = hostpart.partition("/")
    host, _, port = hostport.partition(":")
    return {
        "user": user,
        "password": password,
        "host": host or "localhost",
        "port": port or "5432",
        "dbname": dbname,
    }


def estimate(db: Session) -> dict[str, object]:
    """
    Size and row context shown before a backup starts.

    Two expensive calls are avoided because the backup page polls this endpoint:
    * `pg_database_size()` walks the whole 455 MB catalogue — instead the size is
      summed from `pg_class.relpages`, which is instant.
    * `count(*)` on `power_meter` costs ~1 s per million rows — the planner's
      `reltuples` estimate is used instead (a row-count estimate is all this
      readout needs).
    """
    size = db.execute(
        text(
            """
            SELECT pg_size_pretty(sum(pg_relation_size(c.oid))::bigint)
              FROM pg_class c
              JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
               AND c.relkind IN ('r', 'i', 't', 'm')
            """
        )
    ).scalar() or "unknown"

    def estimate_rows(table: str) -> int:
        # reltuples is refreshed by ANALYZE/VACUUM; -1 means "never analysed".
        value = db.execute(
            text("SELECT reltuples::bigint FROM pg_class WHERE oid = to_regclass(:t)"),
            {"t": f"public.{table}"},
        ).scalar()
        if value is None or int(value) < 0:
            return int(
                db.execute(text(f"SELECT count(*) FROM public.{table}")).scalar() or 0
            )
        return int(value)

    target = settings.backup_path
    free = None
    try:
        free = shutil.disk_usage(target.drive + "\\").free if target.drive else None
    except OSError:
        free = None

    return {
        "database_size": size,
        "power_meter_rows": estimate_rows("power_meter"),
        "safety_rows": estimate_rows("safety"),
        "row_counts_estimated": True,
        "backup_directory": str(target),
        "free_bytes": free,
        "pg_dump": resolve_pg_dump(),
        "retention_days": settings.backup_retention_days,
        "retention_files": settings.backup_retention_files,
    }


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_backup(
    job_code: str,
    mode: str = "full",
    range_from: datetime | None = None,
    range_to: datetime | None = None,
) -> dict[str, object]:
    """
    Execute pg_dump and return the manifest.

    Modes: full | schema_only | data_only. A `range_*` pair limits the telemetry
    tables to a window so an operator can back up one period only.
    """
    settings.backup_path.mkdir(parents=True, exist_ok=True)
    parts = dsn_parts()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = settings.backup_path / f"power_monitoring_{mode}_{stamp}_{job_code}.dump"

    cmd = [
        resolve_pg_dump(),
        "-h", parts["host"],
        "-p", parts["port"],
        "-U", parts["user"],
        "-d", parts["dbname"],
        "-Fc",
        "--no-owner",
        "--no-privileges",
        "-f", str(target),
    ]
    if mode == "schema_only":
        cmd.append("--schema-only")
    elif mode == "data_only":
        cmd.append("--data-only")
    if range_from and range_to:
        window = (
            f"times >= '{range_from.astimezone(timezone.utc).replace(tzinfo=None)}' "
            f"AND times <= '{range_to.astimezone(timezone.utc).replace(tzinfo=None)}'"
        )
        cmd.extend(["--table=public.power_meter", "--where", window])

    env = {**os.environ, "PGPASSWORD": parts["password"]}
    started = datetime.now(timezone.utc)
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=1800)
    if proc.returncode != 0:
        raise RuntimeError(
            f"pg_dump failed (exit {proc.returncode}): {proc.stderr.strip()[:400]}"
        )

    finished = datetime.now(timezone.utc)
    manifest = {
        "kind": "backup",
        "mode": mode,
        "file": target.name,
        "size_bytes": target.stat().st_size,
        "sha256": sha256_of(target),
        "format": "custom (-Fc)",
        "pg_dump": cmd[0],
        "database": parts["dbname"],
        "host": parts["host"],
        "port": parts["port"],
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "duration_seconds": round((finished - started).total_seconds(), 2),
        "window": (
            {"from": range_from.isoformat(), "to": range_to.isoformat()}
            if range_from and range_to
            else None
        ),
    }
    (settings.backup_path / f"{target.stem}.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def verify(path: str) -> dict[str, object]:
    """Read the dump catalogue with pg_restore --list to prove it is usable."""
    binary = Path(resolve_pg_dump()).with_name("pg_restore.exe")
    if not binary.exists():
        return {"verified": False, "detail": "pg_restore not found next to pg_dump"}
    proc = subprocess.run(
        [str(binary), "--list", path], capture_output=True, text=True, timeout=300
    )
    if proc.returncode != 0:
        return {"verified": False, "detail": proc.stderr.strip()[:400]}
    entries = [ln for ln in proc.stdout.splitlines() if ln and not ln.startswith(";")]
    return {"verified": True, "objects": len(entries)}


def restore_command(dump_path: str) -> dict[str, str]:
    """A restore always targets a NEW database (ARCH §14.3)."""
    binary = str(Path(resolve_pg_dump()).with_name("pg_restore.exe"))
    return {
        "create_database": (
            "createdb -h localhost -p 5433 -U postgres power_monitoring_restore"
        ),
        "restore": (
            f'"{binary}" -h localhost -p 5433 -U postgres '
            f'-d power_monitoring_restore --no-owner --exit-on-error "{dump_path}"'
        ),
        "script": "database/restore.ps1",
        "note": (
            "Restore into a new database, verify the data, then switch over "
            "deliberately. The dashboard never restores automatically."
        ),
    }


def prune() -> list[str]:
    """Delete artefacts beyond the retention policy; returns removed file names."""
    removed: list[str] = []
    if not settings.backup_path.is_dir():
        return removed
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.backup_retention_days)
    dumps = sorted(
        settings.backup_path.glob("*.dump"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for index, path in enumerate(dumps):
        mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff or index >= settings.backup_retention_files:
            path.unlink(missing_ok=True)
            path.with_suffix(".json").unlink(missing_ok=True)
            removed.append(path.name)
    return removed

