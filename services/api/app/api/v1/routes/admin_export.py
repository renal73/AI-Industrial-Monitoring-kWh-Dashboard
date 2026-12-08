"""
Admin: Excel export with a user-chosen time range.

The form sends a window, the datasets to include, the panels and a resolution.
Rows above `export_confirm_rows` ask for confirmation and rows above
`export_max_rows` are refused, so nobody accidentally requests a workbook that
Excel cannot open.
"""
from __future__ import annotations

import secrets
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import CurrentUser, admin
from app.db.session import get_db
from app.models import ArchiveJob, AuditLog
from app.services import excel_export, timeutil

router = APIRouter(prefix="/admin/export", tags=["admin:export"])

Resolution = Literal["raw", "hourly", "daily"]


class ExportRequest(BaseModel):
    range_from: datetime
    range_to: datetime
    datasets: list[str] = Field(default_factory=lambda: ["power_meter", "safety"])
    device_ids: list[int] | None = None
    resolution: Resolution = "raw"
    confirm_large: bool = False


def _job_dto(job: ArchiveJob) -> dict:
    return {
        "id": job.job_code,
        "status": job.status,
        "mode": job.mode,
        "file_name": job.file_name,
        "size_bytes": job.size_bytes,
        "sha256": job.sha256,
        "range_from": job.range_from,
        "range_to": job.range_to,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "duration_ms": job.duration_ms,
        "manifest": job.manifest_json,
        "error": job.error_summary,
    }


@router.get("/datasets")
def list_datasets(_user: CurrentUser = Depends(admin)) -> dict:
    """Dataset keys the form can offer, with a human label each."""
    return {
        "datasets": excel_export.DATASETS,
        "resolutions": {
            "raw": "Every sample",
            "hourly": "Hourly average",
            "daily": "Daily average",
        },
        "confirm_rows": settings.export_confirm_rows,
        "max_rows": settings.export_max_rows,
        "export_directory": str(settings.export_path),
    }


@router.post("/estimate")
def estimate(
    payload: ExportRequest,
    _user: CurrentUser = Depends(admin),
    db: Session = Depends(get_db),
) -> dict:
    if payload.range_to <= payload.range_from:
        raise HTTPException(status_code=400, detail="`range_to` must be after `range_from`")
    return excel_export.estimate(
        db,
        payload.range_from,
        payload.range_to,
        payload.datasets,
        payload.device_ids,
        payload.resolution,
    )


@router.get("")
def list_exports(
    _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> list[dict]:
    jobs = (
        db.query(ArchiveJob)
        .filter(ArchiveJob.kind == "export")
        .order_by(ArchiveJob.started_at.desc())
        .limit(50)
        .all()
    )
    return [_job_dto(j) for j in jobs]


@router.post("", status_code=201)
def create_export(
    payload: ExportRequest,
    request: Request,
    user: CurrentUser = Depends(admin),
    db: Session = Depends(get_db),
) -> dict:
    if payload.range_to <= payload.range_from:
        raise HTTPException(status_code=400, detail="`range_to` must be after `range_from`")
    unknown = [d for d in payload.datasets if d not in excel_export.DATASETS]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown datasets: {unknown}")

    check = excel_export.estimate(
        db, payload.range_from, payload.range_to, payload.datasets,
        payload.device_ids, payload.resolution,
    )
    if check["over_hard_limit"]:
        raise HTTPException(
            status_code=413,
            detail=(
                f"{check['rows']:,} rows exceeds the {settings.export_max_rows:,} row limit. "
                "Narrow the time range or choose the hourly/daily resolution."
            ),
        )
    if check["needs_confirmation"] and not payload.confirm_large:
        return {
            "status": "confirmation_required",
            "estimated_rows": check["rows"],
            "sheets_expected": check["sheets_expected"],
            "message": (
                f"About {check['rows']:,} rows will be written across "
                f"{check['sheets_expected']} sheet(s). Re-send with confirm_large=true "
                "or choose an aggregated resolution."
            ),
        }

    job_code = f"EX{secrets.token_hex(4).upper()}"
    job = ArchiveJob(
        job_code=job_code,
        kind="export",
        status="running",
        mode=payload.resolution,
        requested_by=user.username,
        requested_by_id=user.id,
        range_from=payload.range_from,
        range_to=payload.range_to,
        options_json={
            "datasets": payload.datasets,
            "device_ids": payload.device_ids,
            "resolution": payload.resolution,
        },
    )
    db.add(job)
    db.commit()

    started = timeutil.now_utc()
    try:
        manifest = excel_export.run_export(
            db,
            job_code,
            payload.range_from,
            payload.range_to,
            payload.datasets,
            payload.device_ids,
            payload.resolution,
            user.username,
        )
        job.status = "ready"
        job.file_name = str(manifest["file"])
        job.file_path = str(settings.export_path / str(manifest["file"]))
        job.size_bytes = int(manifest["size_bytes"])  # type: ignore[arg-type]
        job.sha256 = str(manifest["sha256"])
        job.manifest_json = manifest
        job.finished_at = timeutil.now_utc()
        job.duration_ms = int((job.finished_at - started).total_seconds() * 1000)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        job.status = "failed"
        job.error_summary = str(exc)[:500]
        job.finished_at = timeutil.now_utc()
        db.commit()
        raise HTTPException(status_code=500, detail=str(exc)[:400]) from exc

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_username=user.username,
            action="export.excel",
            resource_type="archive_job",
            resource_id=job_code,
            detail_json={
                "rows": manifest["rows"],
                "resolution": payload.resolution,
                "datasets": payload.datasets,
            },
            source_ip=request.client.host if request.client else None,
        )
    )
    db.commit()
    return _job_dto(job)


@router.get("/{job_code}/download")
def download_export(
    job_code: str, _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
):
    job = db.query(ArchiveJob).filter(ArchiveJob.job_code == job_code).one_or_none()
    if job is None or not job.file_path:
        raise HTTPException(status_code=404, detail="Export not found")
    return FileResponse(
        job.file_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=job.file_name or f"{job_code}.xlsx",
    )


@router.delete("/{job_code}")
def delete_export(
    job_code: str, _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> dict:
    job = db.query(ArchiveJob).filter(ArchiveJob.job_code == job_code).one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Export not found")
    if job.file_path:
        Path(job.file_path).unlink(missing_ok=True)
        Path(job.file_path).with_suffix(".json").unlink(missing_ok=True)
    job.status = "deleted"
    db.commit()
    return {"ok": True, "id": job_code}

