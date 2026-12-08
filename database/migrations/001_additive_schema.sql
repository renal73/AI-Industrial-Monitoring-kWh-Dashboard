-- 001_additive_schema.sql — part 1/2: registry, identity, alarms.
-- Creates ONLY new application tables. It never alters or drops the
-- acquisition-owned tables `power_meter` and `safety` (verified 2026-11-12:
-- 1,109,350 rows, device_id is text, `times` is naive local time).
BEGIN;

CREATE TABLE IF NOT EXISTS public.panel_devices (
    device_id                 integer PRIMARY KEY,
    slave_address             integer NOT NULL UNIQUE,
    source_key                varchar(16) NOT NULL UNIQUE,
    slug                      varchar(64) NOT NULL UNIQUE,
    display_name              varchar(120) NOT NULL,
    source_name               varchar(120) NOT NULL,
    area_group                varchar(80) NOT NULL,
    group_order               integer NOT NULL DEFAULT 0,
    display_order             integer NOT NULL DEFAULT 0,
    visual_preset             varchar(60) NOT NULL,
    is_active                 boolean NOT NULL DEFAULT true,
    expected_interval_seconds integer DEFAULT 45,
    online_after_seconds      integer DEFAULT 120,
    offline_after_seconds     integer DEFAULT 300,
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    CHECK (device_id = slave_address)
);

CREATE TABLE IF NOT EXISTS public.app_roles (
    id           serial PRIMARY KEY,
    role_code    varchar(20) NOT NULL UNIQUE,
    display_name varchar(60) NOT NULL
);

CREATE TABLE IF NOT EXISTS public.app_users (
    id            serial PRIMARY KEY,
    username      varchar(60) NOT NULL UNIQUE,
    full_name     varchar(120) NOT NULL,
    password_hash text NOT NULL,
    role_id       integer NOT NULL REFERENCES public.app_roles(id),
    is_active     boolean NOT NULL DEFAULT true,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    last_login_at timestamptz
);

CREATE TABLE IF NOT EXISTS public.app_sessions (
    id           serial PRIMARY KEY,
    session_hash varchar(128) NOT NULL UNIQUE,
    user_id      integer NOT NULL REFERENCES public.app_users(id),
    expires_at   timestamptz NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    revoked_at   timestamptz
);
CREATE INDEX IF NOT EXISTS ix_app_sessions_user
    ON public.app_sessions (user_id, expires_at DESC);

CREATE TABLE IF NOT EXISTS public.audit_logs (
    id             bigserial PRIMARY KEY,
    actor_user_id  integer REFERENCES public.app_users(id),
    actor_username varchar(60),
    action         varchar(80) NOT NULL,
    resource_type  varchar(60) NOT NULL,
    resource_id    varchar(80),
    detail_json    jsonb,
    source_ip      varchar(64),
    request_id     varchar(64),
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created ON public.audit_logs (created_at DESC);

CREATE TABLE IF NOT EXISTS public.alarm_rules (
    id               serial PRIMARY KEY,
    rule_code        varchar(40) NOT NULL UNIQUE,
    device_id        integer,
    metric_code      varchar(40) NOT NULL,
    metric_source    varchar(20) NOT NULL DEFAULT 'power_meter',
    operator         varchar(8) NOT NULL,
    warning_value    double precision,
    critical_value   double precision,
    unit_code        varchar(12) NOT NULL DEFAULT '',
    debounce_samples integer NOT NULL DEFAULT 1,
    hysteresis       double precision NOT NULL DEFAULT 0,
    is_enabled       boolean NOT NULL DEFAULT true,
    version          integer NOT NULL DEFAULT 1,
    updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.alarm_events (
    id                 bigserial PRIMARY KEY,
    event_code         varchar(20) NOT NULL UNIQUE,
    alarm_rule_id      integer REFERENCES public.alarm_rules(id),
    rule_code          varchar(40) NOT NULL,
    device_id          integer NOT NULL,
    slug               varchar(64) NOT NULL,
    metric_code        varchar(40) NOT NULL,
    severity           varchar(12) NOT NULL,
    state              varchar(16) NOT NULL DEFAULT 'open',
    measured_value     double precision,
    threshold_value    double precision NOT NULL,
    unit_code          varchar(12) NOT NULL DEFAULT '',
    first_seen_at      timestamptz NOT NULL,
    last_seen_at       timestamptz NOT NULL,
    resolved_at        timestamptz,
    acknowledged_at    timestamptz,
    acknowledged_by    varchar(60),
    resolve_reason     text,
    evidence_start_at  timestamptz NOT NULL,
    evidence_end_at    timestamptz NOT NULL,
    rule_snapshot_json jsonb,
    deduplication_key  varchar(120) NOT NULL,
    CONSTRAINT uq_alarm_events_dedup UNIQUE (deduplication_key)
);
CREATE INDEX IF NOT EXISTS ix_alarm_events_state_last_seen
    ON public.alarm_events (state, last_seen_at DESC);

CREATE TABLE IF NOT EXISTS public.neutral_ground_policy (
    id                           serial PRIMARY KEY,
    version                      integer NOT NULL DEFAULT 1,
    limit_volts                  double precision NOT NULL DEFAULT 20,
    watch_volts                  double precision NOT NULL DEFAULT 15,
    critical_volts               double precision NOT NULL DEFAULT 30,
    hysteresis_volts             double precision NOT NULL DEFAULT 1,
    debounce_samples             integer NOT NULL DEFAULT 2,
    source_device_id             integer NOT NULL DEFAULT 22,
    notify_roles                 varchar(60) NOT NULL DEFAULT 'ADMIN,ENGINEERING',
    pending_engineering_approval boolean DEFAULT true,
    updated_at                   timestamptz NOT NULL DEFAULT now()
);

COMMIT;
