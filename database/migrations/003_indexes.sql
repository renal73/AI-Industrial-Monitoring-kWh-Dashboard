-- 003_indexes.sql — additive query indexes.
--
-- The live database had only primary-key indexes, so `ORDER BY times DESC LIMIT 1`
-- and every history range scan on 1.1M rows did a sequential scan. These are
-- plain CREATE INDEX IF NOT EXISTS: no data change, safe to re-run.
--
-- NOTE for a live maintenance window: switch to
--   CREATE INDEX CONCURRENTLY ...
-- if you cannot take a short lock. IF NOT EXISTS is kept here so the file can be
-- replayed idempotently by the migration runner.
BEGIN;

-- Dominant access path: latest row / range per meter.
CREATE INDEX IF NOT EXISTS ix_power_meter_device_times
    ON public.power_meter (device_id, times DESC);

-- Neutral-to-ground series (device 22 lives in `safety`).
CREATE INDEX IF NOT EXISTS ix_safety_device_times
    ON public.safety (device_id, times DESC);

-- Time-only path used by exports and backups limited to a window.
CREATE INDEX IF NOT EXISTS ix_power_meter_times
    ON public.power_meter (times DESC);

COMMIT;
