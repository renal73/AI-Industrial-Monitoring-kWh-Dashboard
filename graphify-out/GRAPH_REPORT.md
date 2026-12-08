# Graph Report - Power_meter_AI  (2026-11-19)

## Corpus Check
- 173 files · ~94,286 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 4, .css 3, .example 1)

## Summary
- 1291 nodes · 3598 edges · 56 communities (40 shown, 16 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 113 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 39
- Community 40
- Community 41
- Community 43
- Community 44
- Community 45
- Community 46

## God Nodes (most connected - your core abstractions)
1. `useI18n()` - 100 edges
2. `CurrentUser` - 50 edges
3. `fmtDateTime()` - 44 edges
4. `react` - 36 edges
5. `lucide-react` - 34 edges
6. `now_utc()` - 30 edges
7. `useAuth()` - 27 edges
8. `OverviewPage()` - 24 edges
9. `fmt()` - 23 edges
10. `AdminPage()` - 21 edges

## Surprising Connections (you probably didn't know these)
- `main()` --calls--> `hash_password()`  [INFERRED]
  database/seed_admin.py → services/api/app/core/security.py
- `exportCsv()` --calls--> `downloadCsv()`  [EXTRACTED]
  apps/web/app/(dashboard)/analytics/energy/page.tsx → apps/web/lib/format.ts
- `useOverview()` --indirect_call--> `fetchOverview()`  [INFERRED]
  apps/web/lib/api/hooks.ts → apps/web/lib/api/client.ts
- `usePanels()` --indirect_call--> `fetchPanels()`  [INFERRED]
  apps/web/lib/api/hooks.ts → apps/web/lib/api/client.ts
- `useAdminUsers()` --indirect_call--> `fetchAdminUsers()`  [INFERRED]
  apps/web/lib/api/hooks.ts → apps/web/lib/api/client.ts

## Import Cycles
- None detected.

## Communities (56 total, 16 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.05
Nodes (49): _device_or_404(), get_energy(), get_history(), get_neutral_ground(), get_neutral_ground_history(), get_overview(), get_panel(), get_panel_alarms() (+41 more)

### Community 1 - "Community 1"
Cohesion: 0.05
Nodes (78): acknowledgeAlarm(), askAi(), createAdminUser(), del(), fetchAdminUsers(), fetchAlarms(), fetchEnergy(), fetchHistory() (+70 more)

### Community 2 - "Community 2"
Cohesion: 0.07
Nodes (42): chat(), list_insights(), acknowledge(), _audit(), get_alarm(), list_alarms(), resolve(), AckRequest (+34 more)

### Community 3 - "Community 3"
Cohesion: 0.06
Nodes (27): _audit(), create_user(), _dto(), hard_delete_user(), list_users(), update_user(), UserCreate, UserOut (+19 more)

### Community 4 - "Community 4"
Cohesion: 0.10
Nodes (51): EnergyPage(), exportCsv(), PERIODS, QUALITY_COLOR, QUALITY_KEY, LIMIT_KEYS, PowerQualityPage(), PHASE_GROUPS (+43 more)

### Community 5 - "Community 5"
Cohesion: 0.05
Nodes (41): API_ACCOUNTS, DEMO_ACCOUNTS, LoginForm(), LoginPage(), PanelStatusMock(), host, jetbrains, metadata (+33 more)

### Community 6 - "Community 6"
Cohesion: 0.06
Nodes (24): delete_backup(), download_backup(), get_estimate(), list_backups(), restore_command(), verify_backup(), dsn_parts(), estimate() (+16 more)

### Community 7 - "Community 7"
Cohesion: 0.07
Nodes (41): ALLOWED_ROLES, POST(), GET(), ALLOWED_ROLES, POST(), adoptRunningLoop(), getScraperStatus(), isAlive() (+33 more)

### Community 8 - "Community 8"
Cohesion: 0.10
Nodes (30): Props, Props, Props, ALARM_STATE_META, FRESHNESS_META, Props, SEVERITY_META, STATUS_META (+22 more)

### Community 9 - "Community 9"
Cohesion: 0.13
Nodes (28): AdminAiConfigPage(), TOGGLES, AdminAlarmRulesPage(), RULE_KEYS, AdminAuditLogPage(), ENTRIES, AdminBackupPage(), AdminPanelsPage() (+20 more)

### Community 10 - "Community 10"
Cohesion: 0.12
Nodes (21): _as_utc(), create_session(), current_user(), _hash_token(), idle_timeout(), is_idle_expired(), revoke_session(), touch_session() (+13 more)

### Community 12 - "Community 12"
Cohesion: 0.13
Nodes (12): AlarmEvent, NeutralGroundPolicy, AiInsight, EnergyPeriodSummary, AppRole, AppSession, AuditLog, JobRun (+4 more)

### Community 13 - "Community 13"
Cohesion: 0.13
Nodes (23): DashboardLayout(), AppShell(), IngestBanner(), ADMIN_ITEMS, ANALYTICS_ITEMS, MAIN_ITEMS, NavItem, NavRow() (+15 more)

### Community 14 - "Community 14"
Cohesion: 0.10
Nodes (12): components(), live(), ready(), age_seconds(), as_utc(), bucket_floor(), now_db_local(), to_db_local() (+4 more)

### Community 15 - "Community 15"
Cohesion: 0.17
Nodes (25): PanelDetailPage(), Props, Snap(), scraperRequest(), SessionExpiredError, startScraper(), stopScraper(), emptySubscribe() (+17 more)

### Community 16 - "Community 16"
Cohesion: 0.18
Nodes (20): AdminUsersPage(), run(), errText(), MOCK_USERS, DeleteDialog(), Field(), ResetDialog(), RoleDialog() (+12 more)

### Community 17 - "Community 17"
Cohesion: 0.20
Nodes (19): MonitoringPage(), STATUS_FILTERS, InsightList(), OverviewPage(), AlarmDetailDrawer(), AlarmTable(), DataFreshnessBadge(), MetricCard() (+11 more)

### Community 18 - "Community 18"
Cohesion: 0.11
Nodes (23): eslintConfig, devDependencies, eslint@^9, eslint-config-next@16.4.6, tailwindcss@4.3.3, @tailwindcss/turbopack@4.3.3, @types/node@^20, @types/react@^19 (+15 more)

### Community 19 - "Community 19"
Cohesion: 0.12
Nodes (15): clamp(), ease, inCard(), phone(), reduced(), scrub(), still(), stillWhy() (+7 more)

### Community 20 - "Community 20"
Cohesion: 0.16
Nodes (22): Cabinet3D(), Cabinet3DProps, CabinetBounds(), CabinetScrew(), CylinderZ(), DisplayModules(), DoorHandle(), ElectricalControlCabinetModel() (+14 more)

### Community 21 - "Community 21"
Cohesion: 0.11
Nodes (12): BackupRequest, create_backup(), _job_dto(), create_export(), delete_export(), download_export(), estimate(), ExportRequest (+4 more)

### Community 22 - "Community 22"
Cohesion: 0.09
Nodes (3): _EventQuery, FakeDB, _FakeQuery

### Community 23 - "Community 23"
Cohesion: 0.20
Nodes (17): AdminExportPage(), BackupHeader(), BackupHistory(), BackupJob, BackupPanel(), Estimate, mb(), Row() (+9 more)

### Community 24 - "Community 24"
Cohesion: 0.18
Nodes (11): ensure_db_connection(), float_is_finite(), log(), main(), read_one_device(), stop_requested(), wait_with_stop(), close_instrument() (+3 more)

### Community 25 - "Community 25"
Cohesion: 0.17
Nodes (7): checksum(), dsn_from_env(), ensure_ledger(), files(), main(), main(), config_db_postgresql()

### Community 26 - "Community 26"
Cohesion: 0.19
Nodes (10): _ensure_rule(), evaluate_ingest(), ingest_status(), _max_times(), _next_event_code(), _rule(), Dev, Rule (+2 more)

### Community 27 - "Community 27"
Cohesion: 0.15
Nodes (15): AlarmsPage(), exportCsv(), LoadingRow(), PreviewTable(), REPORT_KEYS, ReportKey, ReportsPage(), exportActive() (+7 more)

### Community 28 - "Community 28"
Cohesion: 0.11
Nodes (18): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+10 more)

### Community 29 - "Community 29"
Cohesion: 0.15
Nodes (8): panel_by_slug(), job_alarm_eval(), job_freshness_scan(), job_ingest_watch(), job_insight_gen(), job_quality_eval(), job_vng_eval(), _record()

### Community 30 - "Community 30"
Cohesion: 0.19
Nodes (9): config_modbus(), read_data(), read_data_AHU(), read_float(), _do(), read_input_ahu(), read_long(), read_registers_ahu() (+1 more)

### Community 31 - "Community 31"
Cohesion: 0.27
Nodes (8): AlarmRule, PanelDevice, _breach_start(), _breached(), _cleared(), evaluate(), _metric_value(), _next_code()

### Community 32 - "Community 32"
Cohesion: 0.24
Nodes (6): clean_value(), safe(), save_to_db(), save_to_db_GN(), save_to_postgresql(), save_to_postgresql_GN()

### Community 33 - "Community 33"
Cohesion: 0.20
Nodes (6): activity(), login(), LoginRequest, logout(), me(), MeResponse

### Community 34 - "Community 34"
Cohesion: 0.24
Nodes (7): _clamp(), forecast_points_ml(), _solve(), _series(), test_ml_clamps_and_never_nan(), test_ml_horizons_2_3_4_hours(), test_ml_needs_minimum_history()

### Community 35 - "Community 35"
Cohesion: 0.17
Nodes (12): dependencies, lucide-react@^1.72.0, next@16.4.6, react@19.3.0, react-dom@19.3.0, @react-three/drei@^10.7.9, recharts@^3.10.1, three@^0.187.0 (+4 more)

### Community 36 - "Community 36"
Cohesion: 0.24
Nodes (9): Cabinet(), CabinetProps, ElectricalPanel3D(), ElectricalPanel3DProps, PanelStatus, Scene(), STATUS_COLOR, @react-three/fiber@^9.8.2 (+1 more)

### Community 37 - "Community 37"
Cohesion: 0.33
Nodes (6): AiAnalystPage(), GUARDRAIL_KEYS, AIChatPanel(), QUICK_KEYS, useAskAi(), lucide-react

### Community 38 - "Community 38"
Cohesion: 0.31
Nodes (3): build(), main(), main()

### Community 39 - "Community 39"
Cohesion: 0.39
Nodes (7): Cabinet3D, emptySubscribe(), hasWebGL(), Loading3D(), PanelViewer3D(), Props, STATUS_DOT

### Community 41 - "Community 41"
Cohesion: 0.33
Nodes (6): scripts, build, check:e2e, dev, lint, start

## Knowledge Gaps
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `useI18n()` connect `Community 9` to `Community 4`, `Community 37`, `Community 5`, `Community 39`, `Community 8`, `Community 13`, `Community 15`, `Community 16`, `Community 17`, `Community 23`, `Community 27`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Are the 38 inferred relationships involving `CurrentUser` (e.g. with `create_backup()` and `delete_backup()`) actually correct?**
  _`CurrentUser` has 38 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.053303471444568866 - nodes in this community are weakly interconnected._
- **Why does `react` connect `Community 13` to `Community 35`, `Community 36`, `Community 5`, `Community 4`, `Community 37`, `Community 8`, `Community 9`, `Community 39`, `Community 15`, `Community 16`, `Community 17`, `Community 18`, `Community 20`, `Community 23`, `Community 27`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.0546218487394958 - nodes in this community are weakly interconnected._
- **Why does `CurrentUser` connect `Community 0` to `Community 33`, `Community 2`, `Community 3`, `Community 6`, `Community 10`, `Community 11`, `Community 14`, `Community 21`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.06886338393187708 - nodes in this community are weakly interconnected._