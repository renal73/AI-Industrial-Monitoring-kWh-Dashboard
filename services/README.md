# AI Industrial Operations Analyst — backend

FastAPI service + analytics worker for the monitoring dashboard in `apps/web`.
Everything here was built against the **live** schema, which differs from the
baseline document in a few places (see “Schema reality” below).

## Quick start (Windows, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r services\api\requirements.txt

# 1. Apply additive migrations + seed (safe to re-run)
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m database.migrate

# 2. Create the first administrator (prompts for the password)
.\.venv\Scripts\python.exe -m database.seed_admin --username admin

# 3. Run the API
cd services\api
$env:PYTHONPATH = "."
..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8091

# 4. Run the worker (separate terminal)
..\..\.venv\Scripts\python.exe -m app.worker
```

Then point the dashboard at it:

```dotenv
# apps/web/.env.local
NEXT_PUBLIC_DATA_MODE=api
NEXT_PUBLIC_API_URL=http://127.0.0.1:8091
```

## Layout

```
services/api/app/
  api/v1/routes/   auth, panels, alarms, ai, health, admin_backup, admin_export
  core/            config, security (Argon2id), deps (session + RBAC)
  db/              engine and request-scoped session
  models/          raw (read-only) + application tables + archive jobs
  repositories/    parameterised SQL against power_meter / safety
  schemas/         Pydantic DTOs — field names mirror apps/web/lib/types.ts
  services/        freshness, energy, power quality, neutral-ground, alarms,
                   backup, Excel export, deterministic AI
  worker.py        five idempotent scheduled jobs
database/          migrations (additive), seeds, migration runner, admin seeder
```

## Schema reality (verified on the live database)

| Assumption in the docs | What the database actually has |
|---|---|
| PostgreSQL 5432 | **5433** (`5432` rejects the same password) |
| columns `Vrn`, `Ptot` | **lower-case**: `vrn`, `ptot` |
| `device_id` integer | **`character varying`** (e.g. `'20'`) |
| `times` timestamptz | **`timestamp without time zone`**, written in local time |
| 5-minute sampling | **≈45 s** |
| device 22 in `power_meter` | **absent**; its `vgn` lives in `safety` |
| index on `(device_id, times)` | **none** — added by `003_indexes.sql` |

Consequences, all handled in code:

* `panel_devices.source_key` is how a panel is keyed in `power_meter`; the API
  never casts the text column (that would defeat the index).
* Device 22 is composed from `safety`, with every other metric left `null`.
* `times` is read as the configured zone and serialised as UTC (`...Z`), which is
  what `apps/web/lib/format.ts` expects.
* Freshness defaults follow the observed cadence (`online ≤ 120 s`).
* PostgreSQL `real` can hold `NaN`; those values become `null` so responses stay
  valid JSON and the UI shows `N/A` instead of `0` (PRD §7.3).

## Backup

`POST /api/v1/admin/backup` runs `pg_dump -Fc` on this host and writes outside the
web root (`BACKUP_DIR`, default `E:\PowerMeterBackups`). Each run stores a
manifest (size, SHA-256, pg_dump version, duration) in `archive_jobs`.

* `GET  /admin/backup/{id}/verify` — `pg_restore --list`, proves the file is usable
* `GET  /admin/backup/{id}/download` — streamed through the authorised route
* `GET  /admin/backup/{id}/restore-command` — returns the exact command
* Restoring is **manual only**: `database/restore.ps1` targets a NEW database.

## Excel export

`POST /api/v1/admin/export` builds a workbook for any time range:

* datasets: raw telemetry, `safety`, alarms, energy, power quality
* resolution: every sample, hourly or daily average
* panels: all active, or a chosen subset
* a `metadata` sheet records the window, resolution, panels and the
  `unit_verified=false` caveat
* raw telemetry is split across `power_meter_1..n` because Excel stops at
  1,048,576 rows per sheet
* the API refuses above `EXPORT_MAX_ROWS` and asks for confirmation above
  `EXPORT_CONFIRM_ROWS`

## Tests

```powershell
cd services\api
$env:PYTHONPATH = "."
..\..\.venv\Scripts\python.exe -m pytest tests -q
```

Covers the timezone handling, the unbalance formula, the `NaN` sanitiser and the
neutral-ground threshold ladder (the last is asserted boundary-for-boundary to
match `apps/web/lib/electrical.ts`).
