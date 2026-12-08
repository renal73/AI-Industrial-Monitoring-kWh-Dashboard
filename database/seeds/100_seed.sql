-- 100_seed.sql — reference data. Re-runnable (ON CONFLICT DO NOTHING/UPDATE).
--
-- source_key is how a panel is keyed in power_meter.device_id (text).
-- Device 22 has NO power_meter rows: its Vgn lives in `safety`, and the API
-- composes that panel from there.
BEGIN;

INSERT INTO public.app_roles (role_code, display_name) VALUES
    ('ADMIN', 'Administrator'),
    ('ENGINEERING', 'Engineering'),
    ('VIEWER', 'Viewer')
ON CONFLICT (role_code) DO UPDATE SET display_name = EXCLUDED.display_name;

INSERT INTO public.panel_devices
    (device_id, slave_address, source_key, slug, display_name, source_name,
     area_group, group_order, display_order, visual_preset)
VALUES
    (20, 20, '20', 'lvmdp', 'LVMDP', 'LVMDP', 'Distribution & Utility', 1, 1, 'main-distribution'),
    (21, 21, '21', 'utility', 'Utility', 'Utility', 'Distribution & Utility', 1, 2, 'utility'),
    (22, 22, '22', 'neutral-ground', 'Neutral Ground', 'NETRAL GROUND', 'Distribution & Utility', 1, 3, 'neutral-ground'),
    (30, 30, '30', 'receptacle-lighting-api', 'Receptacle & Lighting API', 'Recaptacle&lighting API', 'Production API', 2, 1, 'branch-panel'),
    (31, 31, '31', 'sdp-api', 'SDP API', 'SDP API', 'Production API', 2, 2, 'branch-panel'),
    (32, 32, '32', 'machine-api', 'Machine API', 'Machine API', 'Production API', 2, 3, 'machine-panel'),
    (33, 33, '33', 'hvac-api', 'HVAC API', 'HVAC API', 'Production API', 2, 4, 'hvac-panel'),
    (34, 34, '34', 'machine-fdf', 'Machine FDF', 'Machine FDF', 'FDF', 3, 1, 'machine-panel'),
    (35, 35, '35', 'ahu-fdf', 'AHU FDF', 'AHU FDF', 'FDF', 3, 2, 'hvac-panel'),
    (80, 80, '80', 'lighting-qc', 'Lighting QC', 'Lighting QC', 'Quality Control (QC)', 4, 1, 'branch-panel'),
    (81, 81, '81', 'receptacle-qc', 'Receptacle QC', 'Receptacle QC', 'Quality Control (QC)', 4, 2, 'branch-panel'),
    (82, 82, '82', 'hvac-qc', 'HVAC QC', 'HVAC QC', 'Quality Control (QC)', 4, 3, 'hvac-panel'),
    (83, 83, '83', 'sdp-qc', 'SDP QC', 'SDP QC', 'Quality Control (QC)', 4, 4, 'branch-panel')
ON CONFLICT (device_id) DO UPDATE SET
    source_key    = EXCLUDED.source_key,
    slug          = EXCLUDED.slug,
    display_name  = EXCLUDED.display_name,
    source_name   = EXCLUDED.source_name,
    area_group    = EXCLUDED.area_group,
    group_order   = EXCLUDED.group_order,
    display_order = EXCLUDED.display_order,
    visual_preset = EXCLUDED.visual_preset;

-- Thresholds are provisional site values pending Engineering approval (PRD §10.3).
INSERT INTO public.alarm_rules
    (rule_code, device_id, metric_code, metric_source, operator,
     warning_value, critical_value, unit_code, debounce_samples, hysteresis)
VALUES
    ('THD-HI',     NULL, 'thd',       'power_meter', '>',  5.0,  8.0,      '%',  3, 0.5),
    ('PF-LO',      NULL, 'pftot',     'power_meter', '<',  0.90, 0.85,     '',   6, 0.02),
    ('CUR-HI',     NULL, 'irn',       'power_meter', '>',  200,  260,      'A',  2, 5),
    ('V-HI',       NULL, 'vrn',       'power_meter', '>',  235,  242,      'V',  3, 2),
    ('V-LO',       NULL, 'vrn',       'power_meter', '<',  215,  208,      'V',  3, 2),
    ('FREQ-DEV',   NULL, 'frequency', 'power_meter', '!=', 49.7, 49.5,     'Hz', 4, 0.1),
    ('VNG-HI',     22,   'vgn',       'safety',      '>',  20,   30,       'V',  2, 1),
    ('STALE-DATA', NULL, 'times',     'app',         '>',  300,  900,      's',  1, 0)
ON CONFLICT (rule_code) DO UPDATE SET
    device_id        = EXCLUDED.device_id,
    metric_code      = EXCLUDED.metric_code,
    metric_source    = EXCLUDED.metric_source,
    operator         = EXCLUDED.operator,
    warning_value    = EXCLUDED.warning_value,
    critical_value   = EXCLUDED.critical_value,
    unit_code        = EXCLUDED.unit_code,
    debounce_samples = EXCLUDED.debounce_samples,
    hysteresis       = EXCLUDED.hysteresis;

INSERT INTO public.neutral_ground_policy
    (id, version, limit_volts, watch_volts, critical_volts, hysteresis_volts,
     debounce_samples, source_device_id, notify_roles, pending_engineering_approval)
VALUES (1, 1, 20, 15, 30, 1, 2, 22, 'ADMIN,ENGINEERING', true)
ON CONFLICT (id) DO NOTHING;

COMMIT;
