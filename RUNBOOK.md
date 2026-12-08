# Menjalankan sistem (Windows)

Tiga proses yang harus hidup agar dashboard menampilkan **data aktual** dan tombol
scraper berfungsi.

> **Aturan host (penting).** Pakai **`127.0.0.1`** untuk dashboard *dan* API, jangan
> campur dengan `localhost`. Dua alasan yang sudah terbukti di mesin ini:
> 1. `localhost` dan `127.0.0.1` adalah **situs berbeda** bagi browser, jadi cookie
>    sesi `SameSite=Lax` tidak dikirim → semua data jadi **401**.
> 2. Di Windows, `localhost` resolve ke IPv6 (`::1`) lebih dulu; kalau API hanya
>    listen IPv4, setiap request menunggu ~2 detik sebelum fallback → halaman
>    tampak "loading selamanya".

## 1. API (FastAPI)

```powershell
cd C:\Users\bbien\Music\Power_meter_AI\services\api
$env:PYTHONPATH = "."
..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8091 --http h11 --no-access-log
```

Cek: <http://127.0.0.1:8091/api/v1/health/ready> → `{"status":"ok","database":"up"}`

> Hanya boleh ada **satu** proses uvicorn di port 8091. Dua proses yang berebut port
> membuat setiap request tertahan ~2 detik. Cek dengan:
> ```powershell
> Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
>   Where-Object { $_.CommandLine -match 'uvicorn' } |
>   Select-Object ProcessId, CommandLine
> ```

## 2. Frontend (mode data nyata)

Browser **tidak** memanggil port API. Ia memanggil `/api/v1/...` pada origin
dashboard sendiri, dan `next.config.ts` mem-proxy ke FastAPI. Jadi:

`apps/web/.env.local` cukup berisi:

```dotenv
NEXT_PUBLIC_DATA_MODE=api
NEXT_PUBLIC_API_URL=
```

> Sebelumnya `NEXT_PUBLIC_API_URL=http://127.0.0.1:8091` membuat browser memanggil
> origin lain. Bila dashboard dibuka lewat `localhost:3100`, `localhost` dan
> `127.0.0.1` dianggap **situs berbeda**, cookie sesi `SameSite=Lax` tidak ikut
> terkirim, dan semua data menjadi **401** (login tetap 200) — dashboard kosong.
> Dengan proxy same-origin itu tidak bisa terjadi lagi, di host mana pun.

Upstream proxy default `http://127.0.0.1:8091`; ubah dengan `API_PROXY_TARGET`
(variabel server, bukan `NEXT_PUBLIC_*`) bila port API berbeda.

```powershell
cd C:\Users\bbien\Music\Power_meter_AI\apps\web
npm run build      # sekali setiap .env.local / kode berubah
npm start          # = next start -H 127.0.0.1 -p 3100
```

Buka **<http://127.0.0.1:3100>** (atau `http://localhost:3100` — keduanya kini
sama-sama berfungsi).

> `npm start` sudah memaksa `-H 127.0.0.1 -p 3100`. `next start` tanpa flag host
> pernah bind ke `::1` saja sehingga browser (IPv4) tidak bisa terhubung sama
> sekali walau proses node hidup.

### Verifikasi cepat (opsional, butuh Chrome/Edge)

```powershell
cd C:\Users\bbien\Music\Power_meter_AI\apps\web
npm run check:e2e                       # http://127.0.0.1:3100
npm run check:e2e -- http://localhost:3100
```

Skrip ini login seperti pengguna, membuka Overview/Monitoring/panel/Power Quality,
lalu melaporkan setiap respons `/api/v1` — `PASSED` berarti tidak ada 401/500 dan
tidak ada halaman yang berhenti di spinner.


## 2b. Akun login

Dibuat oleh `python -m database.seed_admin`, disimpan di tabel `app_users`
(hash Argon2id), bukan lagi daftar di frontend:

| Username | Password | Role |
|---|---|---|
| `admin` | `Admin#2026` | ADMIN |
| `engineering` | `Eng#2026` | ENGINEERING |
| `viewer` | `View#2026` | VIEWER |

Lupa password / mau ganti:

```powershell
cd C:\Users\bbien\Music\Power_meter_AI
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m database.seed_admin --username admin --reset
```

> Di mode `api`, frontend **tidak** memakai akun demo lama (`admin/admin`).
> Password `admin/admin` akan ditolak dengan 401 — itu benar.

## 2c. Auto-logout 15 menit tanpa interaksi

Sesi ditutup otomatis setelah 15 menit operator tidak menyentuh apa pun
(tidak ada klik/ketik/sentuh/scroll). Polling 30 detik **bukan** aktivitas,
sehingga tab yang ditinggal terbuka tidak bisa hidup selamanya.

Cara kerja:

| Lapisan | Aturan |
|---|---|
| Backend | `app_sessions.last_seen_at` hanya di-refresh oleh `POST /api/v1/auth/activity` (throttle 60 detik). `current_user` mencabut sesi + 401 bila `now - last_seen_at > SESSION_IDLE_TIMEOUT_MINUTES` (default 15, migrasi `006_session_idle.sql`). Polling GET tidak pernah menyentuh sesi. |
| Frontend | `IdleWatcher` (di `Providers`) reset jam saat ada interaksi, kirim heartbeat ≤1/menit, cek tiap 10 dtk, lalu `logout()` + `router.replace("/login?reason=idle")`. 401 dari request mana pun juga langsung logout (`/login?reason=expired`). |
| Halaman login | Menampilkan banner "keluar otomatis setelah 15 menit" / "sesi ditolak server" sesuai `?reason=`. |

Mengubah timeout (keduanya harus sama, lalu restart + rebuild web):

```powershell
# .env  (menit, backend — butuh restart uvicorn)
SESSION_IDLE_TIMEOUT_MINUTES=15
```

```dotenv
# apps/web/.env.local  (menit, frontend — butuh npm run build + npm start)
NEXT_PUBLIC_IDLE_TIMEOUT_MINUTES=15
```

Tes: `pytest services/api/tests` (8 tes `test_session_idle.py` — polling tidak
memanjangkan sesi, heartbeat throttle, idle → 401 + revoke). Verifikasi live:
login 200 → set `last_seen_at` 16 menit lalu → `/auth/me` 401
`"Session idle too long"` + `revoked_at` terisi.

## 3. Scraper (dari dashboard)

Buka <http://localhost:3100/admin/scraper> lalu tekan **Start acquisition**.

Tombol itu menulis `Scripting/.scraper.state.json` dan menjalankan
`python main.py --interval 30`. Status yang muncul:

| Status | Arti |
|---|---|
| `idle` | loop tidak berjalan |
| `running` | loop berjalan (pid + uptime tertera) |
| `running · started outside the dashboard` (`adopted`) | loop sudah jalan sebelum web dinyalakan; web mengadopsinya setelah memastikan pid itu benar-benar `main.py` |

**Stop** menulis `Scripting/.scraper.stop`; loop keluar rapi (menutup PostgreSQL
dan melepas port serial) dalam ~1 detik. Kalau 8 detik tidak keluar, proses dibunuh
(`taskkill /T /F`) sebagai fallback.

Port serial bisa dipilih tanpa edit kode: kolom **Serial port** di halaman scraper
(default `COM3`, dari `SCRAPER_PORT` di root `.env`), atau manual
`python main.py --interval 30 --port COM4` bila Windows me-nomor-ulang konverter
USB-RS485. Bila port tidak ada di Windows, Start ditolak dengan pesan jelas
(port mana yang diminta + port hidup yang terlihat) dan loop menunggu port muncul
tanpa polling 13 meter sia-sia.

### Kalau scraper gagal `could not open port 'COM3'`

`FileNotFoundError(2, 'The system cannot find the file specified')` dari pyserial
artinya **Windows tidak melihat COM3 sama sekali** — bukan port sibuk
(sibuk = `Access denied`/`PermissionError`). Di mesin ini `Get-PnpDevice` melapor
`USB Serial Port (COM3)` + `USB Serial Converter` berstatus `Unknown` dengan
`CM_PROB_PHANTOM`: entri OS ada tapi tidak ada perangkat hidup di belakangnya
(kabel tercabut / konverter tidak berdaya / driver FTDI rusak / perlu colok ulang).

Perbaiki berurutan:

1. `Device Manager > Ports` — COM3 harus ada tanpa tanda seru. Bila hilang /
   berseru, cabut-colok konverter USB-RS485, coba port USB lain, instal driver
   FTDI (`CDM` dari ftdichip.com), lalu cek lagi:
   ```powershell
   [System.IO.Ports.SerialPort]::getportnames()
   ```
2. Bila muncul sebagai `COM4` (atau nomor lain), tidak perlu edit kode: isi kolom
   **Serial port** di dashboard dengan `COM4` lalu Start, atau
   `python main.py --interval 30 --port COM4`.
3. Bila tetap `CM_PROB_PHANTOM` / tidak muncul: di Device Manager aktifkan
   `View > Show hidden devices`, hapus entri COM3 yang abu-abu, `Action > Scan
   for hardware changes`, lalu colok ulang konverter.

### Menjalankan scraper manual (tanpa dashboard)

```powershell
cd C:\Users\bbien\Music\Power_meter_AI\Scripting
python main.py --interval 30
```

Dashboard akan **mengadopsi** proses ini sehingga tombol Stop tetap berfungsi.

### Mode monitoring-only lewat START_ALL.bat

Jika `IOA_EXTERNAL_SUPERVISOR=1` (di-set oleh `run_all.py` di proyek AHU),
halaman `/admin/scraper` hanya menampilkan status dan log. Tombol Start/Stop
dan input port disembunyikan, dan route `/api/scraper/start` serta `/stop`
menolak dengan kode `external-supervisor`. Satu-satunya pengendali collector
adalah `DualCollectorSupervisor` di `AHU_Monitoring_Project\run_all.py`.

Untuk menghentikan seluruh sistem, jalankan `STOP_ALL.bat` di folder AHU.

### Kontrol bergantian dari dashboard AHU

Proyek `C:\Users\bbien\Music\AHU_Monitoring_Project` sekarang menjalankan kedua
collector secara bergantian: AHU 60 detik, lalu meter kWh 60 detik, berulang.
Tombol Start/Stop di halaman `/scraper` AHU mengontrol kedua sisi.

Agar jembatan ini aktif, kedua root `.env` harus memakai **nilai yang sama**:

```dotenv
IOA_INTERNAL_TOKEN=<rahasia acak yang sama di kedua proyek>
```

`Power_meter_AI` juga bisa membaca variabel itu lewat `IOA_INTERNAL_TOKEN` di
root `.env` (FastAPI memuatnya) atau environment shell. **Next.js route handler
`/api/scraper/start` dan `/stop` membaca `IOA_INTERNAL_TOKEN` dari
`apps/web/.env.local`**, jadi nilai yang sama harus ada juga di sana; kalau tidak,
AHU mendapat HTTP 403 saat mencoba menyalakan meter. Header `x-ioa-role` lama
tetap hanya untuk UI. Jika token tidak cocok, AHU menampilkan status kWh `UNKNOWN`
dan tidak menebak-nebak data.

Status proses kWh untuk AHU dibaca dari `GET /api/v1/internal/scraper_state`
(FastAPI, membaca `.scraper.state.json`), bukan dari route status Next.js yang
bisa lambat karena memindai port serial.

Notifikasi dua arah:

- Banner `INGEST-STALE` existing tetap dipakai untuk `power_meter` / `safety`.
- Baris kedua di `IngestBanner` muncul ketika kolektor AHU tidak menulis
  cuplikan baru (via `/api/v1/peer/ahu`, dibaca dari API FastAPI proyek ini).
- Di AHU, event `SCRAPER_STALLED` mengikuti ambang 180 dtk (warning) / 360 dtk
  (critical); satu siklus penuh adalah 120 dtk.

## 4. Worker (opsional, untuk alarm & insight)

```powershell
cd C:\Users\bbien\Music\Power_meter_AI\services\api
$env:PYTHONPATH = "."
..\..\.venv\Scripts\python.exe -m app.worker
```

## Urutan mematikan

1. Stop scraper dari dashboard (agar port serial dilepas rapi).
2. `Ctrl+C` uvicorn.
3. `Ctrl+C` `next start`.

## Kalau data berhenti di "Loading" (stuck memuat)

Periksa berurutan; penyebabnya selalu salah satu dari ini:

1. **Server web tidak listen di IPv4.** Cek:
   ```powershell
   Get-NetTCPConnection -State Listen | Where-Object LocalPort -eq 3100 |
     Select-Object LocalAddress,LocalPort,OwningProcess
   ```
   Harus ada `127.0.0.1`. Kalau kosong/`::1` saja padahal proses node hidup, server
   web tidak menerima koneksi — hentikan lalu `npm start` (sudah memaksa
   `-H 127.0.0.1 -p 3100`).
2. **Browser memanggil origin API secara langsung.** Sekarang tidak lagi: semua
   panggilan same-origin `/api/v1` lewat proxy. Kalau `NEXT_PUBLIC_API_URL` diisi
   lagi dengan `http://127.0.0.1:8091`, masalah cookie 401 bisa kembali saat
   dashboard dibuka lewat `localhost:3100` — kosongkan nilainya.
3. **`localhost` memilih IPv6 lebih dulu.** Windows me-resolve `localhost` ke `::1`;
   bila API hanya listen IPv4, tiap request menunggu ~2 detik sebelum fallback.
   Gejala: `health/live` pun butuh ~2.000 ms padahal tidak menyentuh database.
4. **Dua proses uvicorn di port yang sama.** Keduanya berebut socket dan setiap
   request tertahan ~2 detik.

Perbaikan:

- Kosongkan `NEXT_PUBLIC_API_URL`, lalu `npm run build` dan `npm start`.
- Pastikan hanya satu uvicorn:
  ```powershell
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -match 'uvicorn' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  ```

Hasil yang seharusnya (diukur di mesin ini setelah perbaikan):

| Endpoint | Sebelum | Sesudah |
|---|---|---|
| `/health/live` | 2.063 ms | **3 ms** |
| `/panels` | 2.110 ms | **83 ms** |
| `/panels/lvmdp` | 2.111 ms | **21 ms** |
| `/alarms` | 2.073 ms | **16 ms** |
| `/admin/backup/estimate` | 3.147 ms | **504 ms** |

Overview sekarang menampilkan pesan eksplisit untuk dua kegagalan berbeda:
merah "Sesi tidak diterima oleh API (401)" bila cookie tidak terkirim, dan kuning
"Data tidak dapat dibaca: …" untuk kegagalan lain (API mati, 500, jaringan). Chart
dan tabel juga berhenti di pesan error, bukan spinner abadi.

Cek cepat tanpa browser (langsung ke API):

```powershell
# login harus 200, lalu /panels juga 200 (bukan 401)
$s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest 'http://127.0.0.1:8091/api/v1/auth/login' -Method POST -WebSession $s `
  -Body '{"username":"admin","password":"Admin#2026"}' -ContentType 'application/json' -UseBasicParsing | Out-Null
(Invoke-WebRequest 'http://127.0.0.1:8091/api/v1/panels' -WebSession $s -UseBasicParsing).StatusCode
```

Cek lewat proxy (jalur yang dipakai browser):

```powershell
$s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest 'http://127.0.0.1:3100/api/v1/auth/login' -Method POST -WebSession $s `
  -Body '{"username":"admin","password":"Admin#2026"}' -ContentType 'application/json' -UseBasicParsing | Out-Null
(Invoke-WebRequest 'http://127.0.0.1:3100/api/v1/overview' -WebSession $s -UseBasicParsing).StatusCode
```


## Kalau login gagal

Periksa berurutan — tiga penyebab yang pernah terjadi di mesin ini:

1. **`.env` salah password.** `DATABASE_URL` harus memakai password `0000`
   (empat nol). Salah satu penulisan sebelumnya memakai `0` dan API tidak bisa
   menyentuh database, sehingga login selalu gagal.
2. **Variabel environment Windows menimpa `.env`.** Cek:
   ```powershell
   $env:DATABASE_URL        # kosong = baik
   [Environment]::GetEnvironmentVariable('DATABASE_URL','User')
   ```
   Kalau ada isinya, hapus (`Remove-Item Env:DATABASE_URL`) atau betulkan — nilai
   di level proses/OS **selalu menang** atas file `.env`.
3. **Origin tidak terdaftar (CORS).** Hanya berlaku bila `NEXT_PUBLIC_API_URL`
   diisi (panggilan lintas origin). Dengan proxy same-origin, browser tidak pernah
   memanggil API secara langsung sehingga CORS tidak terlibat. Kalau suatu saat
   dashboard dibuka di port lain dan API dipanggil langsung, port itu harus ada di
   `ALLOWED_ORIGINS`.

Verifikasi cepat tanpa browser:

```powershell
cd C:\Users\bbien\Music\Power_meter_AI
$body = '{"username":"admin","password":"Admin#2026"}'
Invoke-WebRequest -Uri 'http://127.0.0.1:8091/api/v1/auth/login' -Method POST `
  -Body $body -ContentType 'application/json' -Headers @{Origin='http://localhost:3100'} -UseBasicParsing |
  Select-Object StatusCode, Content
```

`200` + `{"username":"admin",...,"role":"ADMIN"}` berarti backend dan akun sehat;
kalau begitu masalahnya ada di sisi browser (build lama / origin).

## Kalau data tampak tidak aktual

Periksa berurutan:

1. `apps/web/.env.local` → `NEXT_PUBLIC_DATA_MODE=api`?
2. `npm run build` lalu `npm start` **setelah** mengubah kode / `.env.local`?
3. `http://127.0.0.1:3100/api/v1/health/ready` → `database: up`? (port 3100, bukan
   8091 — itu jalur proxy yang dipakai browser)
4. Scraper `running`? Kalau `idle`, data lama dan semua panel akan jadi *stale*.
   Chip "Scraper" di top bar dan angka "x s ago" di kartu panel harus bergerak
   sendiri tiap 30 detik; kalau tidak, lihat nomor 1–3.
5. Cek umur sampel terakhir:


```powershell
cd C:\Users\bbien\Music\Power_meter_AI
$code = @'
import psycopg2
c = psycopg2.connect(host="localhost", dbname="power_monitoring", user="postgres",
                     password="0000", port=5433, connect_timeout=5)
cur = c.cursor()
cur.execute("SELECT now()-max(times) FROM power_meter")
print("umur sampel terbaru:", cur.fetchone()[0])
c.close()
'@
$code | .\.venv\Scripts\python.exe -
```

Umur di bawah ~2 menit berarti data masuk normal.
