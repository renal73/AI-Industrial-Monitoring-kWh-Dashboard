-- 005_scraper_watchdog.sql — plant heartbeat for the acquisition loop.
--
-- Additive only. The API/worker writes one row per sweep; INGEST-STALE keeps
-- reading max(times) from power_meter/safety, so this table is observability,
-- not a second source of truth. Safe to re-run.
BEGIN;

CREATE TABLE IF NOT EXISTS public.scraper_heartbeats (
    id               bigserial PRIMARY KEY,
    started_at       timestamptz NOT NULL DEFAULT now(),
    sweep_no         integer NOT NULL DEFAULT 0,
    devices_total    integer NOT NULL DEFAULT 13,
    devices_stored   integer NOT NULL DEFAULT 0,
    devices_skipped  integer NOT NULL DEFAULT 0,
    sweep_ms         integer NOT NULL DEFAULT 0,
    note             varchar(200) NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_scraper_heartbeats_started
    ON public.scraper_heartbeats (started_at DESC);

COMMIT;
