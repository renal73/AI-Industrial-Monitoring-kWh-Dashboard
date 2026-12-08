-- 002_analytics_archive.sql — part 2/2: analytics, job ledger, backup/export.
-- Additive only; see 001 for the rationale.
BEGIN;

CREATE TABLE IF NOT EXISTS public.energy_period_summaries (
    id                  bigserial PRIMARY KEY,
    device_id           integer NOT NULL,
    slug                varchar(64) NOT NULL,
    period_start        timestamptz NOT NULL,
    period_end          timestamptz NOT NULL,
    start_counter_kwh   double precision NOT NULL DEFAULT 0,
    end_counter_kwh     double precision NOT NULL DEFAULT 0,
    consumption_kwh     double precision NOT NULL DEFAULT 0,
    quality_status      varchar(20) NOT NULL DEFAULT 'ok',
    calculation_version varchar(30) NOT NULL DEFAULT 'energy-delta-v1',
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.ai_insights (
    id            serial PRIMARY KEY,
    insight_code  varchar(24) NOT NULL UNIQUE,
    title         varchar(200) NOT NULL,
    summary       text NOT NULL,
    scope         varchar(160) NOT NULL,
    window_start  timestamptz NOT NULL,
    window_end    timestamptz NOT NULL,
    evidence_json jsonb,
    model         varchar(60) NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    expires_at    timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS public.job_runs (
    id              bigserial PRIMARY KEY,
    job_name        varchar(60) NOT NULL,
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    status          varchar(16) NOT NULL DEFAULT 'running',
    rows_processed  integer DEFAULT 0,
    error_summary   text,
    idempotency_key varchar(120)
);
CREATE INDEX IF NOT EXISTS ix_job_runs_name_started
    ON public.job_runs (job_name, started_at DESC);

-- One row per backup or Excel export run.
CREATE TABLE IF NOT EXISTS public.archive_jobs (
    id              bigserial PRIMARY KEY,
    job_code        varchar(32) NOT NULL UNIQUE,
    kind            varchar(16) NOT NULL,             -- backup | export
    status          varchar(16) NOT NULL DEFAULT 'queued',
    mode            varchar(24) NOT NULL DEFAULT 'full',
    requested_by    varchar(60),
    requested_by_id integer REFERENCES public.app_users(id),
    range_from      timestamptz,
    range_to        timestamptz,
    options_json    jsonb,
    manifest_json   jsonb,
    file_name       varchar(200),
    file_path       text,
    size_bytes      bigint,
    sha256          varchar(64),
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    duration_ms     integer,
    error_summary   text
);
CREATE INDEX IF NOT EXISTS ix_archive_jobs_kind_started
    ON public.archive_jobs (kind, started_at DESC);
CREATE INDEX IF NOT EXISTS ix_archive_jobs_status ON public.archive_jobs (status);

COMMIT;
