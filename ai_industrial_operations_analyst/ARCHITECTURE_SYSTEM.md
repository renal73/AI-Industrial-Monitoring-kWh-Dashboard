# System Architecture — AI Industrial Operations Analyst

**Version:** 1.0  
**Date:** 11 November 2026  
**Deployment:** On-premises / local network  
**Architecture style:** Modular web application + independent acquisition + analytics worker

---

## 1. Architecture Decisions at a Glance

| Concern | Decision | Rationale |
|---|---|---|
| Frontend | Next.js App Router + TypeScript | Shared layouts, server/client component separation, typed UI |
| 3D | Three.js via React Three Fiber + Drei | Reusable 3D scene components in React; procedural cabinet geometry |
| Backend API | FastAPI + Python | Existing Python ecosystem, validation, analytics, ML integration |
| Database | Existing PostgreSQL `power_monitoring` | Reuse the live source and avoid unnecessary migration |
| Acquisition | Keep current Python Modbus/psycopg2 script | Avoid a second Modbus master/client competing for COM3/RS485 |
| Realtime UI | REST for reads + 30-second polling initially; SSE/WebSocket optional | Data interval is 5 minutes; polling is simpler and adequate for MVP |
| Analytics | Separate Python worker/scheduler | Long-running analysis should not block API requests |
| AI | Read-only tools over approved query/services | Prevent arbitrary SQL and any control-write path |
| Authentication | Secure server-managed session; role authorization in API | Three roles with clear server-side enforcement |
| Deployment | Docker Compose on intranet server | Repeatable local deployment and service isolation |
| Reverse proxy | Nginx or Caddy | One origin, TLS on LAN if certificates are available, routing and headers |

## 2. System Context

```mermaid
flowchart TB
    M[Electrical meters / Modbus RTU] --> RS[RS485 / USB converter COM3]
    RS --> ACQ[Existing Python acquisition script]
    ACQ -->|INSERT readings| PG[(PostgreSQL<br/>power_monitoring)]

    PG --> API[FastAPI backend]
    PG --> WORKER[Analytics / AI worker]
    WORKER -->|derived metrics, alarms, insights| PG

    B[Engineering workstation browser] --> RP[Reverse proxy]
    RP --> WEB[Next.js frontend]
    WEB -->|HTTPS / REST| API
    WEB <-->|Optional SSE or WebSocket| API
    API --> PG
    API --> AUTH[Authentication / RBAC]
    WORKER --> MODEL[Local model runtime / approved internal AI endpoint]
```

### 2.1 Trust boundaries

- Meter/serial acquisition host: trusted industrial data-collection zone.
- Database: restricted server zone; never directly exposed to browsers.
- API and worker: application zone with least-privilege database access.
- Browser clients: untrusted; every requested resource and action must be authorized server-side.
- AI runtime: isolated and read-only with respect to monitoring data.

### 2.2 Critical separation

The Next.js application must never connect directly to PostgreSQL. The browser must never receive PostgreSQL credentials. The acquisition script remains the only service responsible for polling the Modbus meters on COM3 unless the plant explicitly changes the data acquisition design.

## 3. Runtime and Service Responsibilities

### 3.1 Existing acquisition service

**Responsibility:** read the electrical meters and append telemetry to `power_meter`.

- Preserve its current serial/Modbus settings and tested register decoding.
- Confirm each record's `device_id` maps to the corresponding slave address.
- Timestamp each completed reading consistently.
- Ensure database connection failures are logged and retried safely.
- Avoid a retry loop that writes the same successful reading repeatedly without marking duplicates.
- Do not let web/API deployments restart or modify the acquisition service.
- Store DB credentials in an environment variable or protected service configuration, not source code.

### 3.2 Next.js frontend

**Responsibility:** render user experiences and collect user input.

- App Router and TypeScript.
- Server Components for initial, authenticated page composition where appropriate.
- Client Components for charts, interactive filters, 3D Canvas, and live refresh.
- Use a typed API client and centralized error handling.
- Keep access tokens/secrets out of `localStorage`; prefer secure, HttpOnly, SameSite cookies through a server-managed session design.
- Use `dynamic()` with `ssr: false` for browser-only 3D canvas components where needed.
- Keep charts and 3D scenes in separate components so heavy rendering does not block the whole page.

### 3.3 FastAPI backend

**Responsibility:** authenticated, validated application API.

Suggested modules:

- `api/v1/routes/` — route definitions grouped by resource.
- `core/` — settings, logging, security, dependency injection.
- `db/` — SQLAlchemy/psycopg connection, sessions, migrations.
- `models/` — database entities.
- `schemas/` — Pydantic request/response DTOs.
- `services/` — domain logic and query services.
- `repositories/` — parameterized database operations.
- `permissions/` — role and permission checks.
- `tests/` — API, authorization, and data tests.

Keep route functions thin. Put calculations and access rules in testable service functions.

### 3.4 Analytics worker

**Responsibility:** scheduled non-interactive jobs.

Jobs:

1. Freshness scan, e.g. every 60 seconds.
2. Data-quality checks after new samples or on a short schedule.
3. KPI/rollup generation.
4. Alert-rule evaluation.
5. Statistical anomaly scoring at a defined cadence.
6. Forecast refresh at a slower cadence.
7. AI insight generation and expiry.

Use a database-backed job state or a lightweight scheduler for the first deployment. Add Redis/Celery/RQ only if job volume, retries, or concurrency become difficult to manage. The worker must be idempotent: rerunning a job for the same time window must not create duplicate alarm events or duplicate rollups.

## 4. Recommended Repository Structure

```text
ai-industrial-operations-analyst/
├── apps/
│   └── web/                         # Next.js App Router
│       ├── app/
│       │   ├── (auth)/login/
│       │   ├── (dashboard)/overview/
│       │   ├── (dashboard)/monitoring/
│       │   ├── (dashboard)/panels/[slug]/
│       │   ├── (dashboard)/analytics/energy/
│       │   ├── (dashboard)/analytics/power-quality/
│       │   ├── (dashboard)/ai-analyst/
│       │   ├── (dashboard)/alarms/
│       │   ├── (dashboard)/reports/
│       │   └── (dashboard)/admin/
│       ├── components/
│       │   ├── layout/
│       │   ├── overview/
│       │   ├── panels/
│       │   ├── charts/
│       │   ├── three-d/
│       │   ├── alarms/
│       │   └── ui/
│       ├── lib/api/
│       ├── lib/auth/
│       ├── lib/format/
│       ├── config/panel-catalog.json
│       └── tests/
├── services/
│   ├── api/                          # FastAPI
│   │   ├── app/api/v1/routes/
│   │   ├── app/core/
│   │   ├── app/db/
│   │   ├── app/models/
│   │   ├── app/schemas/
│   │   ├── app/repositories/
│   │   ├── app/services/
│   │   └── tests/
│   └── worker/                       # scheduled analytics and AI jobs
├── database/
│   ├── migrations/
│   ├── seeds/
│   └── sql/
├── docs/
│   ├── PRD.md
│   └── ARCHITECTURE_SYSTEM.md
├── infra/
│   ├── docker-compose.yml
│   ├── reverse-proxy/
│   └── backup/
├── .env.example
└── README.md
```

The existing acquisition script can remain in its current repository/host initially. If it is brought into this repository later, keep it as an independent service with separate deployment and ownership.

## 5. Data Architecture

### 5.1 Logical data domains

1. **Raw telemetry:** readings written by the existing acquisition script.
2. **Asset registry:** panel identity, grouping, expected cadence, and 3D visual preset.
3. **Identity and access:** users, roles, sessions, permissions.
4. **Operational events:** alarm rules, alarm events, acknowledgements, and audit history.
5. **Derived analytics:** validated KPIs, aggregates, anomaly scores, forecasts, and AI insights.
6. **System operations:** job runs, health status, and configuration history.

### 5.2 Existing table compatibility

Keep the existing `power_meter` table and its current field names during the first release. The first migration should inspect and document the actual schema before changing it.

Expected source fields from the supplied insert:

```text
device_id,
Vrn, Vsn, Vtn,
Irn, Isn, Itn, Inet, Ignd,
Vrs, Vst, Vtr,
Vavg, Iavg, PFavg, Frequency,
Pr, Ps, Pt, Ptot,
Sr, Ss, St, Stot,
Qr, Qs, Qt, Qtot,
PFr, PFs, PFt, PFtot,
kWh, kVAh, kVARh, thd
```

Expected time column: `times`. This must be checked against the actual DDL. If absent, use a timezone-aware column with a database default, for example:

```sql
ALTER TABLE public.power_meter
ADD COLUMN IF NOT EXISTS times timestamptz NOT NULL DEFAULT now();
```

Only execute this migration after reviewing existing rows and confirming the correct semantics of historical timestamps. A blanket default would assign migration time to old rows that lack a real capture time; that may be misleading. Backfill from a trustworthy source if one exists, otherwise explicitly mark the historical time uncertainty.

### 5.3 Indexes

Start with a B-tree index that supports the dominant query:

```sql
CREATE INDEX IF NOT EXISTS ix_power_meter_device_times
ON public.power_meter (device_id, times DESC);
```

A time-only BRIN index may be evaluated if the table becomes very large and rows are physically correlated by time. Do not add many indexes without measuring write overhead and query plans.

### 5.4 Panel registry table

Suggested schema:

```sql
CREATE TABLE IF NOT EXISTS public.panel_devices (
    device_id          integer PRIMARY KEY,
    slave_address      integer NOT NULL UNIQUE,
    slug               text NOT NULL UNIQUE,
    display_name       text NOT NULL,
    source_name        text NOT NULL,
    area_group         text NOT NULL,
    display_order      integer NOT NULL DEFAULT 0,
    visual_preset      text NOT NULL DEFAULT 'standard-cabinet',
    is_active          boolean NOT NULL DEFAULT true,
    expected_interval_seconds integer NOT NULL DEFAULT 300,
    online_after_seconds       integer NOT NULL DEFAULT 600,
    offline_after_seconds      integer NOT NULL DEFAULT 900,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CHECK (device_id = slave_address)
);
```

Seed data:

| device_id | slug | display_name | area_group | visual_preset |
|---:|---|---|---|---|
| 20 | lvmdp | LVMDP | Distribution & Utility | main-distribution |
| 21 | utility | Utility | Distribution & Utility | utility |
| 22 | neutral-ground | Neutral Ground | Distribution & Utility | neutral-ground |
| 30 | receptacle-lighting-api | Receptacle & Lighting API | Production API | branch-panel |
| 31 | sdp-api | SDP API | Production API | branch-panel |
| 32 | machine-api | Machine API | Production API | machine-panel |
| 33 | hvac-api | HVAC API | Production API | hvac-panel |
| 34 | machine-fdf | Machine FDF | FDF | machine-panel |
| 35 | ahu-fdf | AHU FDF | FDF | hvac-panel |
| 80 | lighting-qc | Lighting QC | Quality Control (QC) | branch-panel |
| 81 | receptacle-qc | Receptacle QC | Quality Control (QC) | branch-panel |
| 82 | hvac-qc | HVAC QC | Quality Control (QC) | hvac-panel |
| 83 | sdp-qc | SDP QC | Quality Control (QC) | branch-panel |

The visual presets are only an initial visual categorization, not a verified cabinet size or physical design.

### 5.5 Users and roles

Suggested tables:

- `app_users`: id, username, full_name, password_hash, role_id, is_active, created_at, updated_at, last_login_at.
- `app_roles`: id, role_code (`ADMIN`, `ENGINEERING`, `VIEWER`), display_name.
- `app_sessions` (if database-backed sessions are selected): hashed session identifier, user_id, expiry, created_at, revoked_at.
- `audit_logs`: actor_user_id, action, resource_type, resource_id, before_json, after_json, source_ip, request_id, created_at.

Never store plaintext passwords. Use a modern password hashing algorithm such as Argon2id through a maintained password-hashing library. Session cookies should be Secure (where TLS is enabled), HttpOnly, and SameSite appropriately. Rotate session IDs on login and privilege changes.

### 5.6 Alarm tables

`alarm_rules`:

- id, rule_code, device_id nullable (null = shared rule), metric_code, operator, warning_value, critical_value, unit_code, debounce_samples, hysteresis, severity, is_enabled, effective_from, effective_to, created_by, updated_at.

`alarm_events`:

- id, alarm_rule_id, device_id, metric_code, severity, state, measured_value, threshold_value, unit_code, first_seen_at, last_seen_at, resolved_at, acknowledged_at, acknowledged_by, evidence_start_at, evidence_end_at, rule_snapshot_json, deduplication_key.

Repeated breaches for the same panel/rule should update the open event. Use a stable deduplication key and transactional upsert/locking to prevent duplicate events from concurrent worker runs.

### 5.7 Analytics tables

Recommended starting tables:

- `panel_metric_rollups`: optional hourly/daily metric summaries (min, max, avg, sample_count, missing_count).
- `energy_period_summaries`: period start/end, panel_id, start_counter, end_counter, consumption, quality_status, calculation_version.
- `anomaly_events`: panel_id, metric set, score, severity, model_version, feature_window, evidence JSON, status.
- `forecasts`: panel_id, metric_code, forecast_at, target_at, predicted_value, lower_bound, upper_bound, model_version, training_window.
- `ai_insights`: question/summary, panel scope, time window, evidence JSON, model/provider, prompt/version identifier, created_at, expires_at, reviewed_by.
- `job_runs`: job_name, started_at, finished_at, status, rows_processed, error_summary, idempotency_key.

Avoid storing every large intermediate feature vector in the main PostgreSQL database. Keep only data required for traceability and operational display; use files/model storage for larger training artefacts if needed.

## 6. Data Flow and API Boundary

### 6.1 Latest panel reading

1. Existing Python collector completes a meter read.
2. Collector inserts a row into `power_meter` with the correct `device_id` and capture time.
3. FastAPI fetches the latest row for the requested device using `ORDER BY times DESC LIMIT 1`.
4. API joins or maps panel metadata from `panel_devices`.
5. Next.js renders the latest values and freshness state.

Example query:

```sql
SELECT DISTINCT ON (pm.device_id)
       pm.*
FROM public.power_meter AS pm
JOIN public.panel_devices AS pd ON pd.device_id = pm.device_id
WHERE pd.is_active = true
ORDER BY pm.device_id, pm.times DESC;
```

Confirm the actual SQL type of `times` and avoid casting it to text in query predicates, because that can prevent efficient index use.

### 6.2 Historical series

- Filter by device ID and a bounded time range.
- Use parameterized queries.
- Return ISO-8601 timestamps and decimal numeric values.
- For longer ranges, query a rollup table or downsample consistently.
- Do not silently round server-side; formatting precision is a presentation policy based on verified meter resolution.

### 6.3 UI refresh cadence

- Initial MVP: browser polls latest/status endpoint every 30 seconds.
- Meter samples are expected every 5 minutes, so repeated UI polling should not create database writes.
- Use caching for panel metadata and short-lived latest-value responses where safe.
- If push updates are later needed, use SSE for server-to-browser events or WebSockets for bidirectional sessions. There is no requirement to implement push before the polling version is stable.

## 7. REST API Contract (Proposed)

Prefix: `/api/v1`

### 7.1 Authentication

| Method | Endpoint | Purpose | Access |
|---|---|---|---|
| POST | `/auth/login` | Authenticate and create a session | Public, rate-limited |
| POST | `/auth/logout` | Revoke current session | Authenticated |
| GET | `/auth/me` | Current user and role | Authenticated |
| POST | `/auth/refresh` | Renew session if supported | Authenticated |

### 7.2 Overview and panels

| Method | Endpoint | Purpose | Access |
|---|---|---|---|
| GET | `/overview` | Plant KPI/status and alert summary | All roles |
| GET | `/panels` | Panel registry with latest status | All roles |
| GET | `/panels/{slug}` | Panel metadata and latest reading | All roles |
| GET | `/panels/{slug}/history?metric=Irn&from=...&to=...` | Historical series | All roles |
| GET | `/panels/{slug}/quality` | Derived quality metrics | All roles |
| GET | `/panels/{slug}/alarms` | Panel event history | All roles |

### 7.3 Analytics and events

| Method | Endpoint | Purpose | Access |
|---|---|---|---|
| GET | `/analytics/energy` | Period energy summaries | All roles |
| GET | `/analytics/power-quality` | Quality metrics by time/panel | All roles |
| GET | `/alarms` | Filterable alarm list | All roles |
| GET | `/alarms/{id}` | Alarm detail/evidence | All roles |
| POST | `/alarms/{id}/acknowledge` | Acknowledge alarm | Admin, Engineering |
| POST | `/alarms/{id}/resolve` | Resolve with reason | Admin, Engineering |
| GET | `/reports/export.csv` | CSV export | Admin, Engineering; Viewer only if approved |

### 7.4 AI endpoints

| Method | Endpoint | Purpose | Access |
|---|---|---|---|
| POST | `/ai/chat` | Ask approved read-only monitoring question | Admin, Engineering; optionally Viewer read-only |
| GET | `/ai/insights` | List existing insights | All roles |
| POST | `/ai/anomalies/run` | Request an approved analysis run | Admin, Engineering |
| GET | `/ai/forecasts` | Read forecast results | All roles |

AI chat must have request limits, bounded time ranges, tool allowlists, and audit logging. Avoid exposing raw SQL text as a public request parameter.

### 7.5 Administration endpoints

- `/admin/users` — Admin only.
- `/admin/panels` — Admin only.
- `/admin/alarm-rules` — Admin only; consider Engineering review workflow later.
- `/admin/ai-config` — Admin only.
- `/admin/audit-logs` — Admin only.
- `/system/health` — authenticated Admin; a separate minimal liveness endpoint may be available to the reverse proxy without sensitive internals.

### 7.6 Example response: panel summary

```json
{
  "device_id": 20,
  "slug": "lvmdp",
  "display_name": "LVMDP",
  "area_group": "Distribution & Utility",
  "status": "online",
  "last_seen_at": "2026-11-11T10:20:00Z",
  "expected_interval_seconds": 300,
  "freshness_age_seconds": 240,
  "latest": {
    "Vrn": 0,
    "Vsn": 0,
    "Vtn": 0,
    "Irn": 0,
    "Isn": 0,
    "Itn": 0,
    "PFtot": 0,
    "Frequency": 0,
    "kWh": 0,
    "thd": 0
  },
  "quality": {
    "is_valid": true,
    "warnings": []
  }
}
```

The numeric zeros above are placeholders for schema illustration, not expected meter readings. In actual responses, preserve null values and real decimal values. Prefer explicit unit metadata per metric once register scaling has been verified.

## 8. Frontend Architecture

### 8.1 App routes

```text
/login
/overview
/monitoring
/panels/[slug]
/analytics/energy
/analytics/power-quality
/ai-analyst
/alarms
/reports
/admin/users
/admin/panels
/admin/alarm-rules
/admin/ai-config
/admin/system-health
/admin/audit-log
```

### 8.2 Shared components

- `AppShell` — sidebar, top bar, content region.
- `SidebarNavigation` — collapsible groups and role-aware links.
- `PanelStatusCard` — identity, latest state, last seen.
- `MetricCard` — value, unit, timestamp, status.
- `TrendChart` — reusable time-series visualization.
- `PhaseComparisonChart` — R/S/T comparison.
- `ElectricalPanelScene` — client-side 3D scene.
- `AlarmTable` and `AlarmDetailDrawer`.
- `AIChatPanel` and `EvidenceReferences`.
- `DataFreshnessBadge` — status label and elapsed time.

### 8.3 State management

- Server/cache state: TanStack Query or SWR for API data, polling, retries, stale-time, and cache invalidation.
- Local UI state: React state for filters, selected metric, date range, and 3D camera controls.
- URL state: selected panel, metric, and date range where shareable navigation is useful.
- Avoid storing backend credentials or long-lived bearer tokens in browser storage.

### 8.4 Rendering strategy

- Use Server Components for shell and data that can be fetched securely on the server.
- Use Client Components for charts and interactive 3D.
- Load Three.js-dependent modules client-side to avoid server-rendering browser APIs.
- Lazy-load heavy 3D scenes below the fold or when a panel tab becomes visible.
- Provide a static fallback card if WebGL is disabled or hardware acceleration is unavailable.

## 9. Isometric 3D Model Architecture

### 9.1 Procedural model first

Implement one parameterized cabinet family using React Three Fiber. Each `panel_devices` row maps to a JSON/TypeScript visual configuration:

```ts
type PanelVisualConfig = {
  deviceId: number;
  slug: string;
  displayName: string;
  areaGroup: string;
  visualPreset: string;
  dimensions: { width: number; height: number; depth: number };
  status: 'normal' | 'warning' | 'critical' | 'stale' | 'offline';
};
```

The dimensions are normalized illustrative proportions until real dimensions are measured. Do not label them in millimetres or imply scale accuracy.

### 9.2 Scene composition

```mermaid
flowchart LR
    PAGE[Panel detail page] --> DATA[Panel metadata + latest status]
    DATA --> CONFIG[Panel visual config]
    CONFIG --> SCENE[ElectricalPanelScene]
    SCENE --> BODY[Cabinet body / door / plinth]
    SCENE --> FRONT[Display / handle / vents / lamps]
    SCENE --> STATUS[Status beacon + accessible label]
    SCENE --> CONTROL[Orbit / zoom / reset]
```

### 9.3 Status mapping

| Application status | Beacon | Text label |
|---|---|---|
| normal | Green | Online / Normal |
| warning | Amber | Warning |
| critical | Red | Critical |
| stale | Amber/grey pulsing disabled by default | Stale data |
| offline | Grey | Offline |

Do not animate a cabinet or imply a breaker has tripped unless the meter/source data actually reports that state. The status beacon is an application overlay, not a physical panel indicator.

### 9.4 Transition to real digital twins

When verified drawings are supplied, convert them to optimized GLB/GLTF. Keep geometry, material, and texture sizes modest for office workstations. Store model version and asset path in panel metadata. Do not include sensitive detailed electrical drawings in public or externally hosted asset repositories.

## 10. Analytics and AI Architecture

### 10.1 Processing pipeline

```mermaid
flowchart TB
    RAW[(power_meter)] --> VALID[Data quality validation]
    VALID --> KPI[Deterministic KPI calculation]
    KPI --> RULE[Threshold / event rules]
    KPI --> FEATURES[Feature builder]
    FEATURES --> ANOM[Anomaly scoring]
    FEATURES --> FORECAST[Forecast pipeline]
    KPI --> SUM[Approved summaries]
    RULE --> DB[(alarm_events)]
    ANOM --> DB
    FORECAST --> FDB[(forecasts)]
    SUM --> AI[Read-only AI assistant]
    DB --> AI
    FDB --> AI
    AI --> INS[(ai_insights)]
    DB --> API[FastAPI]
    FDB --> API
    INS --> API
    KPI --> API
```

### 10.2 Energy counter calculations

For a cumulative counter `C`:

`consumption = C_end - C_start`

Before accepting the delta:

- Confirm the counter is cumulative.
- Detect negative deltas.
- Identify reset/rollover from meter documentation or observed patterns.
- Reject or flag periods with missing samples or implausible jumps.
- Retain start and end sample timestamps and the calculation version.
- Do not interpolate a missing counter reset without clearly recording the method.

### 10.3 Power-quality calculations

Use a metric registry that records:

- Source field(s).
- Engineering unit and scale factor.
- Formula version.
- Nominal/system reference value.
- Valid range and quality checks.
- Applicable meter IDs.
- Threshold source/approver.

For unbalance, choose a documented calculation only after confirming the phase convention and comparable inputs. One possible maximum-deviation formula is `max(abs(phase - average_phase)) / average_phase * 100`, but the project must explicitly select and document the correct definition for the site's purpose.

### 10.4 Anomaly detection

Initial progression:

1. Robust rolling baseline: median and median absolute deviation or percentile bands.
2. Per-metric rule-based deviation.
3. Multivariate model (e.g. Isolation Forest) after enough clean data is accumulated.
4. Evaluate false positive rate and missed-event examples with Engineering before enabling operational notifications.

Use chronological train/test splits. Do not randomly mix adjacent time-series rows across training and test sets.

### 10.5 Forecasting

- Define the forecast target clearly: active power, cumulative energy, or period energy.
- Start with seasonal-naive and statistical baselines.
- Add more complex models only when they improve back-tested error.
- Use a chronological holdout and display prediction intervals.
- Record training window, features, version, and error metrics.

### 10.6 AI Assistant guardrails

AI assistant tools should be domain-specific functions such as:

- `get_latest_panel_status(panel_id)`
- `get_metric_summary(panel_id, metric, start, end)`
- `compare_panels(panel_ids, metric, start, end)`
- `list_alarm_events(filters)`
- `get_energy_summary(panel_id, start, end)`
- `get_anomaly_evidence(anomaly_id)`
- `get_forecast(panel_id, metric, horizon)`

The model must not receive a database connection string. The tool layer enforces role restrictions, date-range limits, panel scope, result limits, and read-only behavior. The system should distinguish measured facts, computed indicators, model outputs, and AI interpretation.

## 11. Role-Based Access Control Matrix

| Capability | Administrator | Engineering | Viewer |
|---|:---:|:---:|:---:|
| View overview and panels | Yes | Yes | Yes |
| View 3D and trends | Yes | Yes | Yes |
| View alarms/events | Yes | Yes | Yes |
| View AI insights | Yes | Yes | Yes |
| Ask AI read-only question | Yes | Yes | Optional; configurable |
| Acknowledge/resolve alarms | Yes | Yes | No |
| Export report | Yes | Yes | Configurable; default No |
| Edit panel metadata | Yes | No | No |
| Edit thresholds/rules | Yes | No (review request may be added later) | No |
| Manage user accounts/roles | Yes | No | No |
| Configure AI provider/secrets | Yes | No | No |
| View audit logs/system details | Yes | Limited operational health | No |

Every write endpoint must check the current user's role/permission. Add tests for both allowed and denied operations.

## 12. Security Design

- Intranet-only network exposure by default.
- Reverse proxy terminates TLS where internal certificate infrastructure exists.
- FastAPI binds to the internal Docker network, not directly to all client networks unless required.
- PostgreSQL listens only on trusted service/host interfaces.
- Separate DB accounts: collector writer, API read-only plus approved application tables, worker limited write to derived tables, migration/admin account used only during deployment.
- Do not let the dashboard API modify raw meter rows.
- Password hashes use Argon2id or another approved modern adaptive password hash.
- Secure, HttpOnly, SameSite session cookies; CSRF protection for cookie-authenticated state-changing requests.
- Rate-limit login and AI chat endpoints.
- Validate and constrain all query parameters; use parameterized SQL.
- Audit user and admin actions, including alarm acknowledgement and configuration changes.
- Rotate the database password previously pasted into chat/source examples.
- Keep `.env` out of version control; provide `.env.example` with placeholder values only.
- Back up secrets/configuration separately and restrict file permissions.
- Do not expose FastAPI interactive docs on a user-facing network in production unless explicitly protected.

## 13. Deployment Architecture (Local Network)

### 13.1 Proposed Docker Compose services

```yaml
services:
  reverse-proxy:
    image: nginx:stable
    ports: ["8080:80"] # use 443 with internal TLS in production
    depends_on: [web, api]

  web:
    build: ../apps/web
    environment:
      INTERNAL_API_URL: http://api:8000/api/v1
    depends_on: [api]

  api:
    build: ../services/api
    environment:
      DATABASE_URL: ${APP_DATABASE_URL}
      SESSION_SECRET: ${SESSION_SECRET}
    expose: ["8000"]

  worker:
    build: ../services/worker
    environment:
      DATABASE_URL: ${WORKER_DATABASE_URL}
    depends_on: [api]

  # PostgreSQL can remain an existing managed service outside Compose.
```

This is a deployment pattern, not a complete production compose file. Image tags, health checks, volumes, resource limits, log rotation, internal TLS, and non-root users must be added before production use.

### 13.2 Existing PostgreSQL options

Preferred first deployment: keep the existing PostgreSQL service and database where it is, create a least-privilege application role, and connect from the API/worker over the trusted LAN. Do not automatically containerize or migrate an already-working production database without a backup and rollback plan.

### 13.3 Network topology

- Operator workstation → internal URL, e.g. `http://power-monitoring.intra` or TLS equivalent.
- Reverse proxy → Next.js and FastAPI on private Docker network.
- API/worker → PostgreSQL on restricted database network.
- Acquisition host → PostgreSQL writer endpoint over approved network path.
- No direct browser-to-database connection.
- No outbound internet required for core dashboard once dependencies and assets are deployed.

### 13.4 Environment variables

`.env.example` should contain placeholders, for example:

```dotenv
APP_ENV=production
APP_DATABASE_URL=postgresql+psycopg://app_reader:CHANGE_ME@postgres-host:5432/power_monitoring
WORKER_DATABASE_URL=postgresql+psycopg://analytics_worker:CHANGE_ME@postgres-host:5432/power_monitoring
SESSION_SECRET=GENERATE_A_LONG_RANDOM_SECRET
APP_BASE_URL=https://power-monitoring.intra
AI_PROVIDER=local
AI_BASE_URL=http://model-runtime:11434
AI_MODEL=SET_APPROVED_MODEL
TZ=Asia/Jakarta
```

Do not copy real passwords or secret values into this file.

## 14. Observability, Backup, and Recovery

### 14.1 Health endpoints

- `/health/live` — process is alive.
- `/health/ready` — required dependencies are reachable.
- `/health/components` — protected detail for Admin: PostgreSQL, worker heartbeat, last successful data sample, AI runtime.

### 14.2 Logs

Structured logs should include timestamp, level, service, request ID, route/job name, user ID where appropriate, device ID where appropriate, and error category. Do not log passwords, session tokens, or database URLs.

### 14.3 Backup

- Schedule database backups according to the plant's recovery-point requirement.
- Keep backup files in a restricted location separate from the database host where possible.
- Retain at least one tested restore point.
- Test restore into a non-production database periodically.
- Back up panel catalog, alarm rules, AI configuration metadata, and model artefacts as appropriate.

### 14.4 Recovery priorities

1. Existing Python acquisition and raw telemetry write path.
2. PostgreSQL availability and integrity.
3. API and dashboard availability.
4. Alert/analytics worker recovery and catch-up.
5. AI model runtime and AI Assistant.

AI should be the first optional component to degrade and the last critical component to recover.

## 15. Performance and Scalability

Expected baseline volume is roughly 3,744 rows/day, or around 1.37 million rows/year for 13 panels at 5-minute sampling, before retries/duplicates. For this scale:

- Start with PostgreSQL and targeted indexes.
- Bound all history queries with a time range.
- Use downsampled/rollup results for long ranges.
- Paginate alarms and audit logs.
- Cache panel metadata and latest summaries briefly.
- Lazy-load 3D and chart components.
- Measure query plans and p95 API latency before adding infrastructure.
- Consider monthly time partitioning only when retention, maintenance, or query performance justifies it.

## 16. Testing Strategy

### 16.1 Unit tests

- Metric unit conversion and precision.
- Energy counter difference/reset/rollover.
- Freshness state calculation.
- Threshold/debounce/hysteresis logic.
- Alarm deduplication.
- Permission checks.
- Anomaly feature generation and output serialization.

### 16.2 Integration tests

- FastAPI to PostgreSQL with representative telemetry.
- Latest row per device.
- Historical range query.
- Viewer denied write operations.
- Engineering can acknowledge alarm but cannot edit global security settings.
- Worker idempotency.
- AI tools cannot issue raw writes or retrieve disallowed data.

### 16.3 Frontend tests

- Sidebar group navigation.
- Each of the 13 slugs resolves correctly.
- Empty/null/stale telemetry states.
- 3D fallback when WebGL is unavailable.
- Chart filter/time range interactions.
- RBAC-based route affordances.

### 16.4 Site acceptance test

Use real readings from all 13 device IDs and have Engineering validate units, formulas, timestamps, panel grouping, 3D labels, alert thresholds, and energy deltas before enabling operational notifications.

## 17. Implementation Order

1. Audit PostgreSQL DDL, timestamp behavior, field units, and meter register map.
2. Seed the panel registry and confirm the four proposed area groups against the plant layout.
3. Build a secured FastAPI read-only connection to raw `power_meter`.
4. Build Next.js App Router shell, sidebar, authentication, and role checks.
5. Implement overview, panel detail template, history query, and freshness state.
6. Add procedural isometric 3D model and map the 13 catalog entries.
7. Add validated KPI calculations, energy summaries, and power-quality views.
8. Add alarm rules, event lifecycle, and audit log.
9. Add statistical anomaly detection and forecasting after data-quality review.
10. Add the read-only AI Assistant using approved tools.
11. Run performance/security tests, backup/restore test, and Engineering acceptance.

## 18. Key Technical Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Unknown unit/scaling | Misleading dashboard and AI output | Verify each meter register and scaling before labelling units |
| Missing or inaccurate timestamps | Wrong trends and freshness state | Audit `times`; correct capture timestamp behavior |
| Parent/child panel double counting | Incorrect plant total | Confirm single-line topology and aggregation rules |
| Counter reset/rollover | Incorrect energy consumption | Track resets and calculation quality explicitly |
| 3D conceptual model mistaken for actual panel | Misleading maintenance context | Label as conceptual until field-verified assets are available |
| AI false positives | Alert fatigue | Start rules-first, evaluate with Engineering, tune thresholds |
| AI hallucination | Incorrect maintenance decision | Read-only tools, evidence references, uncertainty, human review |
| Shared Modbus port contention | Meter polling disruption | Keep one acquisition owner; web app never polls COM3 |
| Database credential exposure | Unauthorized access | Rotate credentials, least privilege, secret storage |
| LAN/server hardware limits | Slow 3D/AI | Benchmark browser GPU and server RAM/VRAM; AI remains optional |

## 19. Official Technical References

- [Next.js App Router](https://nextjs.org/docs/app)
- [Next.js Authentication guide](https://nextjs.org/docs/app/guides/authentication)
- [React Three Fiber introduction and compatibility](https://r3f.docs.pmnd.rs/)
- [FastAPI OAuth2/JWT and password hashing](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [PostgreSQL date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html)
- [PostgreSQL table partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html)

---

## Appendix A — First Database Audit Checklist

Run these before finalizing migrations:

```sql
-- Inspect columns, types, nullability, defaults
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'power_meter'
ORDER BY ordinal_position;

-- Inspect approximate row count and min/max time
SELECT
    COUNT(*) AS row_count,
    MIN(times) AS first_time,
    MAX(times) AS latest_time,
    COUNT(DISTINCT device_id) AS device_count
FROM public.power_meter;

-- Confirm all expected device IDs are present
SELECT device_id, COUNT(*) AS rows,
       MIN(times) AS first_time,
       MAX(times) AS latest_time
FROM public.power_meter
GROUP BY device_id
ORDER BY device_id;

-- Check recent gaps/intervals for a device
SELECT device_id, times,
       times - LAG(times) OVER (PARTITION BY device_id ORDER BY times) AS gap
FROM public.power_meter
WHERE device_id = 20
ORDER BY times DESC
LIMIT 50;
```

If `times` does not exist, do not run the sample queries as-is. Inspect the actual timestamp column first.

## Appendix B — Suggested Initial Data Dictionary

| Field | Intended meaning | Unit status |
|---|---|---|
| `Vrn`, `Vsn`, `Vtn` | Phase-to-neutral voltage R/S/T | Verify meter register and scaling |
| `Vrs`, `Vst`, `Vtr` | Line-to-line voltage RS/ST/TR | Verify |
| `Irn`, `Isn`, `Itn` | Phase current R/S/T | Verify |
| `Inet` | Neutral current | Verify |
| `Ignd` | Ground current | Verify |
| `Vavg`, `Iavg` | Average voltage/current | Verify calculation and unit |
| `PFavg`, `PFr`, `PFs`, `PFt`, `PFtot` | Power factor values | Confirm scale/sign/convention |
| `Frequency` | Supply frequency | Verify Hz scaling |
| `Pr`, `Ps`, `Pt`, `Ptot` | Active power per phase/total | Verify W or kW and sign convention |
| `Sr`, `Ss`, `St`, `Stot` | Apparent power per phase/total | Verify VA or kVA |
| `Qr`, `Qs`, `Qt`, `Qtot` | Reactive power per phase/total | Verify var or kvar and sign convention |
| `kWh`, `kVAh`, `kVARh` | Energy counters | Confirm cumulative behavior, reset, rollover |
| `thd` | Total harmonic distortion | Confirm whether voltage/current THD and scaling |

`thd` is ambiguous if only one column exists. Confirm whether it represents voltage THD, current THD, a selected phase, or a meter-defined aggregate before naming the dashboard KPI.
