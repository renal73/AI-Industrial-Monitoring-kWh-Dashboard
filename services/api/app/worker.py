"""
Scheduled analytics worker (ARCH §3.4).

Five idempotent jobs on a light APScheduler cadence — no Redis/Celery needed at
this data volume. Each run is recorded in `job_runs`.

    python -m app.worker           # run forever with the default schedule
    python -m app.worker --once    # run every job once and exit
"""
from __future__ import annotations

import argparse
import logging
import signal
import sys
import time

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import JobRun
from app.services import alarm_eval, neutral_ground, quality as quality_service
from app.services import timeutil

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s :: %(message)s"
)
log = logging.getLogger("ioa.worker")


def _record(
    db: Session, name: str, status: str, rows: int = 0, error: str | None = None
) -> None:
    db.add(
        JobRun(
            job_name=name,
            status=status,
            rows_processed=rows,
            error_summary=error,
            finished_at=timeutil.now_utc(),
        )
    )
    db.commit()


def job_alarm_eval() -> None:
    """Evaluate every enabled rule and upsert one event per breach."""
    db = SessionLocal()
    try:
        counters = alarm_eval.evaluate(db)
        rows = counters["opened"] + counters["updated"] + counters["closed"]
        _record(db, "alarm_eval", "ok", rows)
        log.info("alarm_eval %s", counters)
    except Exception as exc:  # noqa: BLE001
        log.exception("alarm_eval failed")
        _record(db, "alarm_eval", "failed", 0, str(exc)[:400])
    finally:
        db.close()


def job_ingest_watch() -> None:
    """Watchdog: alarm when power_meter/safety stop receiving rows."""
    db = SessionLocal()
    try:
        from app.services import ingest_watch

        counters = ingest_watch.evaluate_ingest(db)
        rows = counters["opened"] + counters["updated"] + counters["closed"]
        _record(db, "ingest_watch", "ok", rows)
        log.info("ingest_watch %s", counters)
    except Exception as exc:  # noqa: BLE001
        log.exception("ingest_watch failed")
        _record(db, "ingest_watch", "failed", 0, str(exc)[:400])
    finally:
        db.close()


def job_freshness_scan() -> None:
    """Count panels whose newest sample is older than the freshness policy."""
    db = SessionLocal()
    try:
        from app.services.panels import all_summaries

        summaries = all_summaries(db)
        stale = [s for s in summaries if s.freshness != "online"]
        _record(db, "freshness_scan", "ok", len(stale))
        log.info("freshness_scan: %d of %d outside limit", len(stale), len(summaries))
    except Exception as exc:  # noqa: BLE001
        log.exception("freshness_scan failed")
        _record(db, "freshness_scan", "failed", 0, str(exc)[:400])
    finally:
        db.close()


def job_quality_eval() -> None:
    """Power-quality pass; counts panels outside the provisional limits."""
    db = SessionLocal()
    try:
        rows = quality_service.quality_rows(db)
        outside = [r for r in rows if r.within_limits is False]
        _record(db, "quality_eval", "ok", len(outside))
        log.info("quality_eval: %d panel(s) outside limits", len(outside))
    except Exception as exc:  # noqa: BLE001
        log.exception("quality_eval failed")
        _record(db, "quality_eval", "failed", 0, str(exc)[:400])
    finally:
        db.close()


def job_vng_eval() -> None:
    """Neutral-ground pass, reusing the same ladder as the API and the chat."""
    db = SessionLocal()
    try:
        from app.services.panels import panel_by_slug

        panel = panel_by_slug(db, "neutral-ground")
        if panel is None:
            _record(db, "vng_eval", "ok", 0)
            return
        snapshot = neutral_ground.build_snapshot(db, panel)
        _record(db, "vng_eval", "ok", 1 if snapshot.findings else 0)
        log.info("vng_eval: vgn=%s level=%s", snapshot.vgn, snapshot.level)
    except Exception as exc:  # noqa: BLE001
        log.exception("vng_eval failed")
        _record(db, "vng_eval", "failed", 0, str(exc)[:400])
    finally:
        db.close()


def job_insight_gen() -> None:
    """Refresh deterministic insights; expired ones are removed first."""
    db = SessionLocal()
    try:
        from datetime import timedelta

        from app.models import AiInsight
        from app.services.panels import all_summaries

        now = timeutil.now_utc()
        db.query(AiInsight).filter(AiInsight.expires_at < now).delete()

        stale = [s for s in all_summaries(db) if s.freshness != "online"]
        if stale:
            db.add(
                AiInsight(
                    insight_code=f"INS-{int(time.time()) % 100000}",
                    title=f"{len(stale)} panel(s) outside the freshness limit",
                    summary=", ".join(
                        f"{s.display_name} ({s.freshness_age_seconds}s)" for s in stale[:5]
                    ),
                    scope="plant",
                    window_start=now - timedelta(hours=1),
                    window_end=now,
                    evidence_json=[
                        {"label": s.slug, "value": s.freshness} for s in stale[:5]
                    ],
                    model="freshness-scan-v1",
                    expires_at=now + timedelta(hours=12),
                )
            )
        db.commit()
        _record(db, "insight_gen", "ok", len(stale))
        log.info("insight_gen done (%d stale panels)", len(stale))
    except Exception as exc:  # noqa: BLE001
        log.exception("insight_gen failed")
        _record(db, "insight_gen", "failed", 0, str(exc)[:400])
    finally:
        db.close()


JOBS: dict[str, tuple] = {
    "alarm_eval": (job_alarm_eval, 60),
    "ingest_watch": (job_ingest_watch, 60),
    "freshness_scan": (job_freshness_scan, 60),
    "quality_eval": (job_quality_eval, 300),
    "vng_eval": (job_vng_eval, 60),
    "insight_gen": (job_insight_gen, 900),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analytics worker")
    parser.add_argument("--once", action="store_true", help="run each job once and exit")
    args = parser.parse_args(argv)

    if args.once:
        for name, (fn, _interval) in JOBS.items():
            log.info("running %s", name)
            fn()
        return 0

    scheduler = BackgroundScheduler(timezone="Asia/Jakarta")
    for name, (fn, seconds) in JOBS.items():
        scheduler.add_job(fn, "interval", seconds=seconds, id=name, max_instances=1)
    scheduler.start()
    log.info("worker started with %d jobs", len(JOBS))

    stopping = {"stop": False}

    def handle(signum, _frame):  # noqa: ANN001
        log.info("signal %s received, shutting down", signum)
        stopping["stop"] = True

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)

    try:
        while not stopping["stop"]:
            time.sleep(1)
    finally:
        scheduler.shutdown(wait=False)
        log.info("worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())

