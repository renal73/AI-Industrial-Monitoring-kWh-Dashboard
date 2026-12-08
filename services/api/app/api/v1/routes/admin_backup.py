"""
Admin: database backups (ARCH §14.3).

Only ADMIN may trigger, list, download or delete a dump. Files live outside the web
root and are streamed through this authorised endpoint.
"""
from __future__ import annotations

import secrets
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, admin
from app.db.session import get_db
from app.models import ArchiveJob, AuditLog
from app.services import backup, timeutil

router = APIRouter(prefix="/admin/backup", tags=["admin:backup"])


class BackupRequest(BaseModel):
    mode: Literal["full", "schema_only", "data_only", "window"] = "full"
    range_from: datetime | None = None
    range_to: datetime | None = None


def _job_dto(job: ArchiveJob) -> dict:
    return {
        "id": job.job_code,
        "kind": job.kind,
        "status": job.status,
        "mode": job.mode,
        "file_name": job.file_name,
        "size_bytes": job.size_bytes,
        "sha256": job.sha256,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "duration_ms": job.duration_ms,
        "range_from": job.range_from,
        "range_to": job.range_to,
        "requested_by": job.requested_by,
        "manifest": job.manifest_json,
        "error": job.error_summary,
    }


@router.get("/estimate")
def get_estimate(
    _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> dict:
    """Size, row counts, destination and the pg_dump that will be used."""
    return backup.estimate(db)


@router.get("")
def list_backups(
    _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> list[dict]:
    jobs = (
        db.query(ArchiveJob)
        .filter(ArchiveJob.kind == "backup")
        .order_by(ArchiveJob.started_at.desc())
        .limit(50)
        .all()
    )
    return [_job_dto(j) for j in jobs]


@router.post("", status_code=201)
def create_backup(
    payload: BackupRequest,
    request: Request,
    user: CurrentUser = Depends(admin),
    db: Session = Depends(get_db),
) -> dict:
    """Run pg_dump synchronously; the dataset is ~390 MB and takes a few seconds."""
    if payload.mode == "window" and not (payload.range_from and payload.range_to):
        raise HTTPException(
            status_code=400, detail="Window mode needs range_from and range_to"
        )

    job_code = f"BK{secrets.token_hex(4).upper()}"
    job = ArchiveJob(
        job_code=job_code,
        kind="backup",
        status="running",
        mode=payload.mode,
        requested_by=user.username,
        requested_by_id=user.id,
        range_from=payload.range_from,
        range_to=payload.range_to,
    )
    db.add(job)
    db.commit()

    started = timeutil.now_utc()
    try:
        manifest = backup.run_backup(
            job_code,
            mode="full" if payload.mode == "window" else payload.mode,
            range_from=payload.range_from,
            range_to=payload.range_to,
        )
        job.status = "ready"
        job.file_name = str(manifest["file"])
        job.file_path = str(backup.settings.backup_path / str(manifest["file"]))
        job.size_bytes = int(manifest["size_bytes"])  # type: ignore[arg-type]
        job.sha256 = str(manifest["sha256"])
        job.manifest_json = manifest
        job.finished_at = timeutil.now_utc()
        job.duration_ms = int((job.finished_at - started).total_seconds() * 1000)
        db.commit()
        backup.prune()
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
            action="backup.create",
            resource_type="archive_job",
            resource_id=job_code,
            detail_json={"mode": payload.mode, "size": job.size_bytes},
            source_ip=request.client.host if request.client else None,
        )
    )
    db.commit()
    return _job_dto(job)


@router.get("/{job_code}/verify")
def verify_backup(
    job_code: str, _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> dict:
    job = db.query(ArchiveJob).filter(ArchiveJob.job_code == job_code).one_or_none()
    if job is None or not job.file_path:
        raise HTTPException(status_code=404, detail="Backup not found")
    return backup.verify(job.file_path)


@router.get("/{job_code}/restore-command")
def restore_command(
    job_code: str, _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> dict:
    job = db.query(ArchiveJob).filter(ArchiveJob.job_code == job_code).one_or_none()
    if job is None or not job.file_path:
        raise HTTPException(status_code=404, detail="Backup not found")
    return backup.restore_command(job.file_path)


@router.get("/{job_code}/download")
def download_backup(
    job_code: str, _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
):
    job = db.query(ArchiveJob).filter(ArchiveJob.job_code == job_code).one_or_none()
    if job is None or not job.file_path:
        raise HTTPException(status_code=404, detail="Backup not found")
    return FileResponse(
        job.file_path,
        media_type="application/octet-stream",
        filename=job.file_name or f"{job_code}.dump",
    )


@router.delete("/{job_code}")
def delete_backup(
    job_code: str, _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> dict:
    job = db.query(ArchiveJob).filter(ArchiveJob.job_code == job_code).one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Backup not found")
    if job.file_path:
        Path(job.file_path).unlink(missing_ok=True)
        Path(job.file_path).with_suffix(".json").unlink(missing_ok=True)
    job.status = "deleted"
    db.commit()
    return {"ok": True, "id": job_code}

