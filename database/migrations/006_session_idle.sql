-- 006_session_idle.sql — idle-timeout support for app_sessions.
--
-- Supports "sign out after N minutes without operator interaction".
-- `last_seen_at` is refreshed ONLY by explicit interaction
-- (POST /api/v1/auth/activity, throttled); the 30 s dashboard polling
-- never touches it, so silence really means the operator walked away.
-- Additive only. Safe to re-run.
BEGIN;

ALTER TABLE public.app_sessions
    ADD COLUMN IF NOT EXISTS last_seen_at timestamptz NOT NULL DEFAULT now();

CREATE INDEX IF NOT EXISTS ix_app_sessions_last_seen
    ON public.app_sessions (last_seen_at DESC);

COMMIT;
