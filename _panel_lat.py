"""Latency of every request the panel-detail page makes (temporary helper)."""
import http.cookiejar
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "http://localhost:8091/api/v1"
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
op.open(
    urllib.request.Request(
        f"{BASE}/auth/login",
        data=json.dumps({"username": "admin", "password": "Admin#2026"}).encode(),
        headers={"Content-Type": "application/json"},
    ),
    timeout=30,
).read()

now = datetime.now(timezone.utc)
h24 = now - timedelta(hours=24)


def q(path, **params):
    return path + "?" + urllib.parse.urlencode(params) if params else path


checks = [
    ("panel", q("/panels/lvmdp")),
    ("alarms", q("/alarms", slug="lvmdp")),
    ("insights", "/ai/insights"),
    ("ng snapshot", "/panels/lvmdp/neutral-ground"),
    ("ng series 24h", q("/panels/lvmdp/neutral-ground/history", **{"from": h24.isoformat(), "to": now.isoformat()})),
    ("hist Ptot 24h", q("/panels/lvmdp/history", metric="Ptot", **{"from": h24.isoformat(), "to": now.isoformat()})),
    ("hist Irn 24h", q("/panels/lvmdp/history", metric="Irn", **{"from": h24.isoformat(), "to": now.isoformat()})),
    ("hist Isn 24h", q("/panels/lvmdp/history", metric="Isn", **{"from": h24.isoformat(), "to": now.isoformat()})),
    ("hist Itn 24h", q("/panels/lvmdp/history", metric="Itn", **{"from": h24.isoformat(), "to": now.isoformat()})),
    ("backup estimate", "/admin/backup/estimate"),
]

print(f"{'endpoint':20}{'ms':>9}{'KB':>9}  note")
total = 0
for label, path in checks:
    t0 = time.perf_counter()
    try:
        raw = op.open(f"{BASE}{path}", timeout=180).read()
        ms = (time.perf_counter() - t0) * 1000
        total += ms
        note = ""
        try:
            payload = json.loads(raw)
            if isinstance(payload, dict) and "points" in payload:
                note = f"points={len(payload['points'])}"
        except Exception:  # noqa: BLE001
            pass
        print(f"{label:20}{ms:9.0f}{len(raw)/1024:9.1f}  {note}")
    except Exception as exc:  # noqa: BLE001
        ms = (time.perf_counter() - t0) * 1000
        print(f"{label:20}{ms:9.0f}{0:9.1f}  ERROR {type(exc).__name__}")

print(f"{'TOTAL':20}{total:9.0f}")
