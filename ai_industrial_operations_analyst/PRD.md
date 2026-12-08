# Product Requirements Document (PRD)

## AI Industrial Operations Analyst

**Document version:** 1.0  
**Date:** 11 November 2026  
**Status:** Baseline specification for MVP and phased development  
**Deployment target:** Company local network / intranet  
**Primary stack:** Next.js + TypeScript, FastAPI + Python, PostgreSQL, React Three Fiber

---

## 1. Executive Summary

AI Industrial Operations Analyst is an internal web application for monitoring electrical energy and power-quality data from 13 electrical panels. The existing Python acquisition script reads the Modbus meters over RS485 (COM3) and inserts readings into PostgreSQL. The web application will reuse that data pipeline rather than opening another Modbus connection from the browser or web server.

The product combines:

1. A plant-wide overview of electrical conditions and energy use.
2. A grouped sidebar with an individual detail page for each electrical panel.
3. Five-minute telemetry monitoring, historical trends, and energy analytics.
4. An interactive isometric 3D cabinet visualization for every panel.
5. Power-quality indicators, configurable alerts, and event history.
6. AI-assisted analysis, anomaly detection, and forecasting.
7. Role-based access for Administrator, Engineering, and Viewer.

The system is an **engineering decision-support and monitoring platform**. It is not a protection relay, safety interlock, breaker controller, or substitute for approved electrical protection systems. AI findings must be presented as recommendations with supporting measurements, not as automatic operating commands.

## 2. Problem Statement

Electrical meter readings are already collected and stored in PostgreSQL, but users need a unified interface to understand the condition of the plant and individual panels. Raw values alone do not quickly answer questions such as:

- Which panel is currently reporting data?
- Which panel has an abnormal voltage, current, frequency, power factor, or THD reading?
- How does a panel's load compare with its historical pattern?
- Is energy consumption increasing compared with the previous shift, day, or week?
- What changed before an alert was raised?
- What does the data suggest, and which readings support the conclusion?

The application will turn the current data into a practical, auditable monitoring workflow for Engineering.

## 3. Product Goals and Success Metrics

### 3.1 Goals

- Present the latest available readings for all 13 panels in one overview.
- Provide a consistent detail page for every panel.
- Show panel identity and status through a reusable isometric 3D model.
- Make five-minute data easy to inspect over selectable historical ranges.
- Calculate electrical KPIs and highlight data-quality problems.
- Detect unusual patterns and create traceable alerts.
- Let an authorized user ask natural-language questions about approved monitoring data.
- Keep the initial solution deployable entirely inside the company network.

### 3.2 Proposed acceptance metrics

| Area | MVP acceptance target |
|---|---|
| Panel coverage | All 13 configured device IDs are visible and mapped correctly |
| Freshness | Each panel shows its last reading timestamp and freshness state |
| Data interval | The UI and analytics identify the expected interval as 5 minutes |
| Panel detail | Every panel has a latest-value view and historical trend page |
| 3D | Each panel page renders its own catalog-configured isometric model |
| RBAC | Admin, Engineering, and Viewer permissions are enforced by the API, not only hidden in the UI |
| Alerts | Acknowledgement, severity, source panel, time, and evidence are recorded |
| AI traceability | Every AI insight stores its source time range, input metrics, model/rule version, and generation time |
| Local deployment | Application can operate on the intranet without a public cloud dependency for core monitoring |
| Reliability | A failed AI service does not stop raw data collection or normal dashboard access |

These are product acceptance targets, not claims about the current database or acquisition script.

## 4. Users and Roles

### 4.1 Administrator

Responsible for system configuration and user administration.

- Create, deactivate, and reset application users.
- Assign roles.
- Maintain panel metadata and display grouping.
- Configure alarm rules, thresholds, and freshness policy.
- Configure AI providers/models and feature availability.
- View audit records and system health.
- Access all monitoring, analytics, and reports.

### 4.2 Engineering

Primary operational user.

- View the plant overview and all configured panels.
- Inspect live and historical measurements.
- Use 3D panel views.
- View and acknowledge alarms.
- Run approved analyses and ask the AI Assistant questions.
- Export reports and data where permitted.
- Cannot manage users, roles, secrets, or global security settings.

### 4.3 Viewer

Read-only audience.

- View overview, panel pages, 3D models, dashboards, and approved reports.
- View alarm history and AI insights.
- Cannot acknowledge alarms, change thresholds, manage accounts, or edit configurations.

**Authorization rule:** permissions must be checked in FastAPI service/API dependencies. Hiding a button in Next.js is not an access-control mechanism.

## 5. Scope

### 5.1 MVP scope

- Login and logout.
- Role-based access control for the three roles.
- Plant overview with 13 panel status cards.
- Grouped and collapsible sidebar.
- Dynamic panel detail route using a single reusable page template.
- Current values and 24-hour / 7-day / 30-day trends.
- Isometric procedural 3D cabinet model for all 13 catalog entries.
- Data freshness monitoring and basic data validation.
- Basic power-quality calculations where the input values and units are confirmed.
- Configurable rule-based alarms.
- Alarm list, detail, acknowledgement, and audit trail.
- Energy analytics based on cumulative meter counters.
- AI insight framework with a guarded read-only assistant.
- CSV export for authorized users.
- Local-network deployment and backup/restore procedure.

### 5.2 Post-MVP / phased scope

- More advanced anomaly models after enough clean historical data is available.
- Energy and load forecasting with confidence intervals.
- Shift/calendar comparisons and scheduled reports.
- Model performance monitoring and feedback from Engineering.
- Imported GLB/GLTF assets when actual cabinet drawings, dimensions, and photos are available.
- Optional notifications through an approved internal channel.
- More granular permissions, per-area access restrictions, and multi-site support if required.

### 5.3 Out of scope for this product

- Direct remote switching or breaker operation.
- Modbus control writes from the web application.
- Replacing electrical protection devices, SCADA safety functions, or an approved energy-meter system.
- Automatic diagnosis of equipment failure without engineering review.
- Treating an AI-generated statement as a certified electrical engineering assessment.

## 6. Panel Inventory and Navigation Grouping

The `device_id` is confirmed to match the Modbus `slave_address`.

| Group | Device ID | Panel name | Suggested sidebar label |
|---|---:|---|---|
| Distribution & Utility | 20 | LVMDP | LVMDP |
| Distribution & Utility | 21 | Utility | Utility |
| Distribution & Utility | 22 | NETRAL GROUND | Neutral Ground |
| Production API | 30 | Recaptacle&lighting API | Receptacle & Lighting API |
| Production API | 31 | SDP API | SDP API |
| Production API | 32 | Machine API | Machine API |
| Production API | 33 | HVAC API | HVAC API |
| FDF | 34 | Machine FDF | Machine FDF |
| FDF | 35 | AHU FDF | AHU FDF |
| Quality Control (QC) | 80 | Lighting QC | Lighting QC |
| Quality Control (QC) | 81 | Receptacle QC | Receptacle QC |
| Quality Control (QC) | 82 | HVAC QC | HVAC QC |
| Quality Control (QC) | 83 | SDP QC | SDP QC |

**Naming note:** the source label `Recaptacle&lighting API` appears to contain a spelling error. Preserve the original source name in the data migration if it is already used elsewhere, but display the normalized label `Receptacle & Lighting API`. The display name can be edited by an Administrator.

### 6.1 Sidebar structure

- Overview
- Real-Time Monitoring
- Electrical Panels (collapsible groups)
  - Distribution & Utility
    - LVMDP
    - Utility
    - Neutral Ground
  - Production API
    - Receptacle & Lighting API
    - SDP API
    - Machine API
    - HVAC API
  - FDF
    - Machine FDF
    - AHU FDF
  - Quality Control (QC)
    - Lighting QC
    - Receptacle QC
    - HVAC QC
    - SDP QC
- Energy Analytics
- Power Quality
- AI Analyst
- Alarms & Events
- Reports
- Administration (Administrator only)
  - Users & Roles
  - Panel Configuration
  - Alarm Rules
  - AI Configuration
  - System Health
  - Audit Log

The sidebar grouping is a proposed logical grouping based on the panel names and must be confirmed against the plant's actual electrical single-line diagram / area ownership before release.

## 7. Product Information Architecture and Pages

### 7.1 Overview (`/overview`)

The overview is the default landing page after login.

Required components:

- Plant status summary: total panels, normal, warning, critical, stale/offline.
- Latest total active power (`Ptot`) only after its unit and aggregation meaning are verified.
- Energy consumption summary based on changes in cumulative kWh counters.
- Latest frequency and power-factor summaries, with clear indication if a value is unavailable.
- Panel cards grouped by area.
- Alert summary and recent events.
- Data-updated timestamp and system connection state.
- Trend chart for the selected plant/area and time range.

The plant-level active-power total must only be calculated across meters that represent non-overlapping electrical branches. Do not add parent and child meters together if they measure the same downstream load.

### 7.2 Real-Time Monitoring (`/monitoring`)

- Table/grid of all 13 panels.
- Latest values and freshness state.
- Filters by group, status, and panel name.
- Search by name or device ID.
- Last-reading timestamp in local time (Asia/Jakarta).
- Automatic refresh. Recommended initial client polling: every 30 seconds; the meter itself is expected to record about every 5 minutes.
- If the backend is unreachable, retain the last values but mark them as stale and show the last successful refresh time.

### 7.3 Panel detail (`/panels/[slug]`)

All 13 panels use one dynamic detail template.

Required sections:

1. Panel header: name, device ID, group, status, last update.
2. Isometric 3D cabinet: rotate, zoom, reset camera; show a status beacon and meter display as illustrative interface elements.
3. Electrical snapshot: phase voltages, phase currents, average voltage/current, frequency, power factor, active/reactive/apparent power, energy counters, THD.
4. Phase comparison: R/S/T charts for current, voltage, and phase power.
5. Trend charts: selected metric and time window.
6. Power-quality section: voltage/current imbalance, frequency deviation, PF, THD, and configured limits.
7. Alarm history and AI insights related to this panel.
8. Data-quality status and timestamp.

A metric must be shown as `N/A` when it is null, invalid, unverified, or unsupported; do not silently convert it to zero.

### 7.4 Energy Analytics (`/analytics/energy`)

- Energy change by panel, group, and selected period.
- Daily and hourly consumption trends.
- Shift comparisons when the site defines shift start/end times.
- Top consumers and contribution percentages where meter topology allows comparison.
- CSV export.

`kWh` is treated as a cumulative counter unless the meter manual confirms otherwise. Consumption for a period is calculated from counter differences, with explicit handling for meter reset, rollover, missing intervals, and negative deltas. Never sum all raw `kWh` samples to calculate consumption.

### 7.5 Power Quality (`/analytics/power-quality`)

- Voltage and current phase values.
- Voltage/current imbalance.
- Power-factor trend.
- Frequency trend.
- THD trend.
- Configured limits and breach duration.
- Panel-to-panel comparison, subject to comparable meter type and topology.

All limits must be configurable and approved by Engineering. The product must not hard-code a universal pass/fail limit without considering the supply standard, meter accuracy, measurement point, and company criteria.

### 7.6 AI Analyst (`/ai-analyst`)

Capabilities planned:

- Ask about latest panel conditions.
- Explain changes in selected metrics over a time range.
- Summarize alarms and recurring abnormalities.
- Compare equivalent panels or periods.
- Provide an energy trend summary.
- Detect and explain anomalies.
- Generate forecasts after the required data-quality and history checks pass.

Every answer must show the panels and time range used, relevant values, data freshness, and a link to the underlying trend or alarm. When data is insufficient, the assistant must say so rather than invent a diagnosis.

### 7.7 Alarms & Events (`/alarms`)

- Active alarms and historical events.
- Filters by severity, group, panel, status, and date range.
- Alarm detail with rule, actual value, threshold, first-seen time, last-seen time, and evidence window.
- Engineering acknowledgement with user and timestamp.
- Alarm state lifecycle: `open`, `acknowledged`, `resolved`, `suppressed`.
- Repeated readings within one continuous breach should update the existing active event instead of creating a new event every five minutes.

### 7.8 Reports (`/reports`)

- Panel summary for a selected period.
- Energy consumption report.
- Power-quality report.
- Alarm and anomaly report.
- CSV export in MVP; PDF report can be added after layout and approval requirements are defined.

### 7.9 Administration (`/admin/*`)

- Users, roles, active state, password reset.
- Panel identity, group, display order, and enabled state.
- Meter scaling/unit metadata and data-quality checks.
- Alarm limits, hysteresis, debounce, and severity.
- AI provider/model selection and feature toggles.
- System component health and backup status.
- Audit log.

## 8. 3D Isometric Panel Experience

### 8.1 MVP approach

Use React Three Fiber (Three.js rendered through React) to create a procedural, reusable cabinet model. Each panel is a catalog entry with its own identity, display label, group, visual preset, proportions, and live status. This allows all 13 panels to have distinct configured instances without maintaining 13 unrelated 3D codebases.

The initial models are **isometric conceptual cabinet illustrations**, not verified physical replicas. No exact internal breaker layout, busbar position, cable entry, dimensions, or manufacturer identity will be implied without reference drawings or field photos.

### 8.2 Common visual elements

- Cabinet body, door, top cap, base/plinth.
- Door frame and handle.
- Meter display window.
- Three phase indicator lights (R/S/T) as visual elements only.
- Status beacon tied to application data freshness/alarm state.
- Ventilation slots and nameplate.
- Ground shadow and neutral industrial background.

### 8.3 Interactions

- Orbit/rotate and zoom.
- Reset camera.
- Responsive canvas.
- Tooltip/side panel for device ID, group, status, and last update.
- Optional selectable visual hotspots in later phase.
- Status colors: normal, warning, critical, stale, offline. Color is supplementary; text labels and icons must also identify status.

### 8.4 3D asset evolution

When physical fidelity is required, collect per-panel: front/side photos, cabinet width/height/depth, door count, ventilation pattern, meter make/model, visible device arrangement, and preferably CAD/STEP/GLB source. Replace or supplement the procedural mesh with optimized GLB/GLTF files. Keep panel telemetry and 3D asset identity separated so visual assets can be replaced without changing the data schema.

## 9. Telemetry and Data Requirements

### 9.1 Confirmed source

- Database: `power_monitoring`.
- Database engine: PostgreSQL.
- Existing acquisition: Python / `psycopg2` and Modbus RTU over RS485.
- Serial port in the supplied configuration: `COM3`.
- Expected polling/storage interval: 5 minutes.
- Confirmed mapping: `device_id` equals Modbus `slave_address`.
- Existing table: `power_meter`.

The provided database password must not be reused in application source code, committed files, frontend bundles, or container images. Rotate the exposed password and use environment variables or a secret file with restricted access.

### 9.2 Source columns

The supplied insert contains:

`device_id`, `Vrn`, `Vsn`, `Vtn`, `Irn`, `Isn`, `Itn`, `Inet`, `Ignd`, `Vrs`, `Vst`, `Vtr`, `Vavg`, `Iavg`, `PFavg`, `Frequency`, `Pr`, `Ps`, `Pt`, `Ptot`, `Sr`, `Ss`, `St`, `Stot`, `Qr`, `Qs`, `Qt`, `Qtot`, `PFr`, `PFs`, `PFt`, `PFtot`, `kWh`, `kVAh`, `kVARh`, `thd`.

The application must keep the original field names in the ingestion compatibility layer. Unit and scale metadata must be confirmed from the meter register map before a value is labelled W/kW, VA/kVA, var/kvar, V, A, Hz, %, or otherwise converted.

### 9.3 Time field

The historical monitoring design expects a timestamp field named `times`. The insert shown in the initial message did not include `times`, so verify whether the existing table already has `times DEFAULT now()` or a trigger. If it does not, add a timezone-aware timestamp column with a database default. Prefer PostgreSQL `timestamptz`, store UTC internally, and display local time in `Asia/Jakarta`.

### 9.4 Expected data volume

At 13 panels and one record per panel every 5 minutes:

- 12 readings per hour per panel.
- 288 readings per day per panel.
- 3,744 records per day across 13 panels.
- Approximately 1.37 million records per 365-day year.

This estimate excludes retries, duplicate rows, and additional meter points. A normal PostgreSQL table with appropriate indexes is a reasonable starting point; partitioning or TimescaleDB should be considered only when measured query/maintenance needs justify it.

### 9.5 Freshness states

Initial configurable policy:

| State | Suggested rule for a 5-minute interval |
|---|---|
| Online | Latest valid reading is no more than 10 minutes old |
| Delayed | More than 10 minutes and no more than 15 minutes old |
| Offline / stale | More than 15 minutes old, or no reading exists |

The Administrator may tune these values after observing real acquisition jitter. The UI must show the timestamp so users can see why a panel is marked stale.

### 9.6 Data quality

Check for:

- Missing device ID or unknown device ID.
- Missing timestamp.
- Future timestamp beyond clock tolerance.
- Duplicate readings.
- Null/non-finite values.
- Values outside meter-configured physical plausibility ranges.
- Abrupt counter reset/rollover.
- Unexpected interval gaps.
- Out-of-order inserts.

Never discard the original raw measurement solely because a derived validation rule fails. Preserve it and mark its quality status.

## 10. Electrical Analysis Requirements

### 10.1 Derived metrics

- Per-phase voltage and current trend.
- Current and voltage unbalance using configured formula and documented meter phase convention.
- Frequency deviation from configured nominal frequency.
- Power-factor trend and configured limit.
- THD trend and configured limit.
- Energy delta from cumulative counters.
- Load trend and peak value over a selected period.

### 10.2 Formula governance

The formula definitions, phase convention, units, sign convention, and expected meter accuracy must be documented in the implementation. For example, a maximum-deviation-from-average unbalance calculation can be used only after confirming which phase measurements are comparable and whether the plant wants that particular definition. A formula selected for monitoring must not be described as a regulatory compliance test unless the required method and measurement conditions are met.

### 10.3 Threshold governance

- Thresholds are per metric and optionally per panel.
- Admin can configure values; Engineering should review/approve the site values before use.
- Support warning and critical levels, delay/debounce, hysteresis, and optional suppression windows.
- Record threshold version with each generated event.

## 11. AI and Analytics Requirements

### 11.1 Layered AI roadmap

**Layer 1 — Deterministic calculations and rules (MVP foundation)**

- Data validation, threshold checks, freshness checks, and KPI calculations.
- Plain-language explanation templates for rule events.
- Every result is reproducible and traceable.

**Layer 2 — Statistical anomaly detection**

- Rolling median / robust z-score for simple deviations.
- Isolation Forest or another suitable model for multivariate patterns after feature scaling and data validation.
- Separate model per panel or peer group only when data volume supports it.
- Capture model version, training window, features, threshold, and score.

**Layer 3 — Forecasting**

- Start with seasonal/statistical baselines.
- Evaluate more complex models only against a chronological holdout and a naive baseline.
- Show prediction intervals and error metrics; do not present a single forecast as certainty.
- Require enough history to capture the plant's weekly/shift pattern. The minimum history should be selected after inspecting data completeness and operating schedule.

**Layer 4 — AI Assistant**

- Natural-language interface backed by a restricted set of read-only data tools.
- Retrieve panel metadata, approved KPI summaries, trends, events, and model outputs.
- Generate SQL only through a controlled query layer or predefined parameterized query templates; never expose unrestricted database credentials or arbitrary write-capable SQL to an LLM.
- Every answer cites the panel(s), time window, readings, and relevant event IDs inside the application.
- If context is insufficient or readings are stale, say so.

### 11.2 Local-network deployment

Core monitoring, rules, charting, and data storage must work without external internet access. For AI, prefer a locally hosted model or an internally approved inference endpoint if the company requires data to remain on-premises. Model choice depends on server RAM/VRAM, response-time requirements, data-governance approval, and Bahasa Indonesia/English needs. The system must degrade gracefully to rules-based insights if the AI model is unavailable.

### 11.3 Safety constraints

- AI is read-only and advisory.
- No LLM-generated Modbus writes or switching actions.
- No auto-reset, bypass, or suppression of safety alarms.
- Show uncertainty and evidence.
- Require an Engineering user to review operational recommendations.

## 12. Non-Functional Requirements

| Category | Requirement |
|---|---|
| Availability | Monitoring UI and API should recover automatically after a service restart; ingestion remains independent |
| Performance | Overview should load within an agreed internal LAN target under normal load; initial target: p95 under 3 seconds for cached/latest summaries |
| Freshness | New stored data should be reflected within one UI polling cycle after it is committed |
| Security | Authenticated access, server-side RBAC, least privilege, password hashing, secure session cookies, audit events |
| Network | Intranet-only by default; no public inbound access required |
| Compatibility | Modern Chromium-based browsers on engineering workstations |
| Accessibility | Status must not rely on color alone; keyboard-accessible navigation and chart labels |
| Maintainability | Shared panel templates, typed API contracts, database migrations, automated tests |
| Observability | Health endpoints, structured logs, request IDs, job status, and service metrics |
| Backup | Scheduled PostgreSQL backup and tested restore procedure |
| Data integrity | Raw readings remain immutable to the dashboard application; corrections are tracked rather than silently overwriting history |

## 13. Functional Requirements and IDs

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | Login/logout and session expiry | Must |
| FR-002 | Enforce Admin, Engineering, Viewer permissions in backend | Must |
| FR-003 | Display all 13 configured panels and confirmed device mappings | Must |
| FR-004 | Display latest reading and freshness for every panel | Must |
| FR-005 | Provide a dynamic detail page for each panel | Must |
| FR-006 | Render a configured isometric 3D cabinet for each panel | Must |
| FR-007 | Display latest electrical readings without rounding away useful precision | Must |
| FR-008 | Plot historical readings by metric and period | Must |
| FR-009 | Calculate energy delta correctly from cumulative counters | Must |
| FR-010 | Provide data-quality checks and visible invalid/stale state | Must |
| FR-011 | Configure alert thresholds and debounce/hysteresis | Must |
| FR-012 | Create, acknowledge, resolve, and audit alarm events | Must |
| FR-013 | Display power-quality metrics with approved formulas and units | Must |
| FR-014 | Provide rule-based analytical summaries | Must |
| FR-015 | Provide guarded read-only AI Assistant | Should |
| FR-016 | Provide anomaly model evaluation and scoring | Should |
| FR-017 | Provide load/energy forecasting | Should |
| FR-018 | Export authorized reports to CSV | Must |
| FR-019 | Manage users, panels, thresholds, AI configuration | Must for Admin |
| FR-020 | Show system/worker/DB health | Should |

## 14. User Stories

- As an Engineering user, I want to see all 13 panels at a glance so I can identify which one needs attention.
- As an Engineering user, I want to open a panel and inspect its isometric model, readings, trends, and alerts in one place.
- As an Engineering user, I want to compare phase current and voltage so I can investigate phase imbalance.
- As an Engineering user, I want to ask why a panel was flagged and see the readings behind the conclusion.
- As a Viewer, I want to see monitoring data and reports without being able to alter settings.
- As an Administrator, I want to maintain device labels, groupings, thresholds, and accounts without editing code.

## 15. Acceptance Criteria (MVP)

1. Login redirects users to the overview and the API rejects unauthenticated requests.
2. A Viewer attempting to acknowledge an alarm or edit a threshold receives an authorization error.
3. All 13 device IDs appear once in the panel catalog and map to the correct Modbus addresses.
4. For each panel, the latest valid reading is selected by timestamp, not by an assumed row order.
5. A panel with no recent reading shows stale/offline and the last timestamp.
6. Historical charts query by both `device_id` and time range and preserve sufficient numeric precision.
7. Energy consumption is calculated from cumulative counter differences and handles reset/rollover conditions explicitly.
8. Each panel slug opens a panel-specific name and model, while sharing one detail-page template.
9. An alarm event stores the rule/threshold snapshot and can be acknowledged by Engineering or Admin.
10. AI output never performs a write operation and displays its evidence window.
11. If the AI service is unavailable, monitoring and rule-based alarms continue to function.
12. An intranet workstation can load the dashboard without direct internet access after the deployment assets are installed.

## 16. Risks, Assumptions, and Open Decisions

### Assumptions confirmed by the project owner

- Python acquisition script already exists and will remain the source of Modbus collection.
- `device_id` equals `slave_address` for the listed panels.
- Data is stored approximately every 5 minutes.
- Frontend will use Next.js.
- Deployment is on the company local network.
- 3D direction is isometric.
- All listed AI capabilities are desired as a roadmap.
- Login with three roles is required: Administrator, Engineering, Viewer.
- Sidebar should combine area/group headings and individual panel links.

### Items to verify during implementation

- Whether `power_meter.times` exists and has a database default.
- Actual SQL types, units, decimal scale, register scaling, and sign convention for each source field.
- Whether all meters report at exactly the same timestamp or with small read-time offsets.
- Whether `kWh`, `kVAh`, and `kVARh` are cumulative counters and their rollover/reset behavior.
- Electrical topology: parent/child relationships and which panels may be safely aggregated.
- Nominal voltage/frequency and company-approved thresholds per meter/panel.
- Shift schedule, operating calendar, and panel ownership.
- Server hardware available for local AI inference.
- Whether the database is already used by other systems and what migration window is acceptable.
- Physical cabinet photos, dimensions, and CAD/STEP/GLB assets for accurate digital twins.

## 17. Recommended Delivery Phases

| Phase | Deliverables | Exit criteria |
|---|---|---|
| 0. Discovery & data audit | Inspect schema, units, timestamp, register map, panel topology, LAN host | Field dictionary and panel map approved |
| 1. Platform foundation | Next.js shell, FastAPI, migrations, RBAC, health checks, Docker Compose | Login and secured API working on intranet |
| 2. Monitoring MVP | Overview, sidebar, panel detail, charts, latest-value/freshness | All 13 panels display correct live/history data |
| 3. 3D panel layer | Shared isometric cabinet component and 13 catalog instances | All panel pages render correct label and live state |
| 4. Electrical intelligence | KPI calculations, quality checks, rules, alarm lifecycle | Engineering validates calculations and thresholds |
| 5. AI Analyst | Read-only assistant, anomaly scoring, initial forecast | Outputs traceable and validated against historical periods |
| 6. Hardening | Performance, security review, backups, restore test, operator documentation | Site acceptance test passed |

## 18. References

- [Next.js App Router documentation](https://nextjs.org/docs/app)
- [Next.js authentication guide](https://nextjs.org/docs/app/guides/authentication)
- [React Three Fiber documentation](https://r3f.docs.pmnd.rs/)
- [FastAPI security with OAuth2/JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [PostgreSQL date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html)
- [PostgreSQL table partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html)
