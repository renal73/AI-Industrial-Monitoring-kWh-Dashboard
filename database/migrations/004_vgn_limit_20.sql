-- 004_vgn_limit_20.sql — lower the neutral–ground warning limit 24 V -> 20 V.
--
-- Site decision: watch/info at 15 V, warning at 20 V, critical at 30 V.
-- Re-runnable: plain UPDATEs guarded by WHERE, safe to replay.
BEGIN;

UPDATE public.neutral_ground_policy
   SET version = version + 1,
       limit_volts = 20,
       watch_volts = 15,
       critical_volts = 30,
       pending_engineering_approval = false
 WHERE id = 1 AND limit_volts <> 20;

UPDATE public.alarm_rules
   SET warning_value = 20,
       critical_value = 30,
       version = version + 1
 WHERE rule_code = 'VNG-HI'
   AND (warning_value <> 20 OR critical_value <> 30);

COMMIT;