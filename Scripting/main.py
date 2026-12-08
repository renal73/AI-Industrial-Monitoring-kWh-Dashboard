"""
Acquisition loop for the 13 Modbus power meters.

Run from the terminal (unchanged behaviour):
    python main.py

Run from the dashboard (scraper control):
    python main.py --interval 30

Stopping:
    Ctrl+C in the terminal, or — when started from the dashboard — the web app
    writes `Scripting/.scraper.stop`, which this loop checks once a second so it
    can close PostgreSQL and release the serial port instead of being killed mid-write.
"""

import argparse
import math
import os
import sys
import time
from pathlib import Path

from read_data_PM import (
    config_modbus,
    close_instrument,
    read_data,
    read_GN,
    display_Voltage_GN,
    display_data,
)
from insert_data import clean_value, save_to_postgresql, save_to_postgresql_GN
from db_config import config_db_postgresql

# Flag written by the dashboard's Stop button; checked once per second.
STOP_FILE = Path(__file__).with_name(".scraper.stop")

# Serial port is configurable so Windows re-enumeration (COM3 -> COM4, ...)
# does not require editing code. PowerShell currently reports the FTDI
# converter as CM_PROB_PHANTOM, i.e. the OS entry exists but no live device
# backs it — pyserial then raises FileNotFoundError(2) on open.
#   set SCRAPER_PORT=COM4   (or add SCRAPER_PORT=COM4 to the root .env)
SERIAL_PORT = os.environ.get("SCRAPER_PORT", "COM3").strip() or "COM3"

# Daftar konfigurasi device (semua di satu bus RS485 -> satu port serial).
devices = [
    {'port': SERIAL_PORT, 'slave_address': 20},  # LVMDP
    {'port': SERIAL_PORT, 'slave_address': 21},  # Utility
    {'port': SERIAL_PORT, 'slave_address': 22},  # NETRAL GROUND
    {'port': SERIAL_PORT, 'slave_address': 30},  # Recaptacle&lighting API
    {'port': SERIAL_PORT, 'slave_address': 31},  # SDP API
    {'port': SERIAL_PORT, 'slave_address': 32},  # Machine API
    {'port': SERIAL_PORT, 'slave_address': 33},  # HVAC API
    {'port': SERIAL_PORT, 'slave_address': 34},  # Machine FDF
    {'port': SERIAL_PORT, 'slave_address': 35},   # AHU FDF
    {'port': SERIAL_PORT, 'slave_address': 80},   # Lighting QC
    {'port': SERIAL_PORT, 'slave_address': 81},   # Receptacle QC
    {'port': SERIAL_PORT, 'slave_address': 82},   # HVAC QC
    {'port': SERIAL_PORT, 'slave_address': 83}   # SDP QC
    # Tambahkan konfigurasi device lainnya
    # {'port': SERIAL_PORT, 'slave_address': 50}
]


def list_serial_ports():
    """Return e.g. ['COM3', 'COM4']; [] when pyserial finds nothing."""
    try:
        from serial.tools import list_ports
        return [p.device for p in list_ports.comports()]
    except Exception:
        return []


def describe_serial_error(exc, port):
    """Translate a raw pyserial OSError into an actionable one-liner."""
    msg = str(exc)
    if isinstance(exc, FileNotFoundError) or "could not open port" in msg:
        found = list_serial_ports()
        hint = (
            f"port '{port}' not found by Windows (cable unplugged, converter "
            f"unpowered, or Windows re-enumerated it). Available now: "
            f"{found if found else 'none'}. Check Device Manager > Ports, "
            f"re-plug the USB-RS485 converter, and set SCRAPER_PORT to the "
            f"live COM name if it changed."
        )
        return f"could not open port '{port}': {hint}"
    if "Access is denied" in msg or "PermissionError" in msg or isinstance(exc, PermissionError):
        return (
            f"could not open port '{port}': Access denied — another program "
            f"(another scraper, Modbus poller, or serial monitor) already "
            f"holds it. Stop the other holder, then start again."
        )
    return f"could not open port '{port}': {exc}"


def log(message):
    """Single-line status output; flushed so the dashboard can tail it live."""
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def stop_requested():
    return STOP_FILE.exists()


def float_is_finite(value):
    """Grafana contract: None/NaN/Inf are gaps (skip row), never fake 0."""
    if value is None:
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def ensure_db_connection(pg_conn):
    """Reconnect when Postgres dropped the handle mid-sweep (no crash)."""
    if pg_conn is not None:
        try:
            cur = pg_conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            return pg_conn
        except Exception:
            try:
                pg_conn.close()
            except Exception:
                pass
    log("db connection lost -> reconnecting")
    return config_db_postgresql()


def wait_with_stop(seconds):
    """
    Sleep in 1-second steps so Stop is honoured within a second instead of after
    the whole interval. Returns True when a stop was requested.
    """
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if stop_requested():
            return True
        time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
    return stop_requested()


def read_one_device(pg_conn, config):
    """Read and store one meter; never raises so one dead meter can't kill a sweep.

    Returns (device_id, stored_bool, detail). `stored=False` means the row was
    skipped (dead meter / safe() failure / DB error) — the sweep continues.
    `safe()` maps None->0 for live `double precision` columns but CANNOT save
    a `NOT NULL real/row with no DEFAULT` (`thd`, `times` default ok), so this
    wrapper pre-checks thd/Vgn before touching the DB. That is the root fix for
    the "0/13 stored" symptom:previously one None `thd` aborted the whole
    INSERT after 36 Modbus reads.
    """
    device_id = config['slave_address']

    instrument = None
    try:
        instrument = config_modbus(config['port'], device_id)

        if device_id == 22:
            # Neutral-to-ground meter exposes a single register (Vgn) in `safety`.
            # `safety.vgn` is real NOT NULL with no DEFAULT: skip, don't fake 0.
            data_gn = read_GN(instrument)
            display_Voltage_GN(device_id, data_gn)
            vgn = data_gn.get('Vgn')
            if vgn is None or not float_is_finite(vgn):
                log(f"device {device_id} (neutral-ground) Vgn missing -> row skipped (no fake 0)")
                return device_id, False, "vgn-missing"
            try:
                save_to_postgresql_GN(pg_conn, device_id, data_gn)
            except Exception as exc:
                log(f"ERROR device {device_id} (neutral-ground) save failed: {exc}")
                return device_id, False, f"save: {exc}"
            log(f"device {device_id} (neutral-ground) Vgn={vgn}")
            return device_id, True, "ok"

        data = read_data(instrument)
        try:
            display_data(device_id, data)
        except Exception:
            pass
        # `Ignd` is legitimately unpopulated (no ground CT -> NaN/None) and is
        # stored as NULL by save_to_postgresql. Every OTHER field is a real
        # measurement, so a gap there still skips the row (no fake 0) and the
        # panel correctly goes stale/offline until the bus recovers.
        bad = []
        for k, v in data.items():
            try:
                clean_value(k, v)
            except ValueError:
                bad.append(k)
        if bad:
            log(f"device {device_id} skipped: non-finite {bad} -> row skipped (no fake 0)")
            return device_id, False, f"non-finite: {bad}"
        try:
            save_to_postgresql(pg_conn, device_id, data)
        except Exception as exc:
            log(f"ERROR device {device_id} save failed: {exc}")
            return device_id, False, f"save: {exc}"
        log(f"device {device_id} Ptot={data.get('Ptot')} kW")
        return device_id, True, "ok"
    except Exception as exc:
        msg = str(exc)
        if "could not open port" in msg or isinstance(exc, (FileNotFoundError, PermissionError)):
            detail = describe_serial_error(exc, config['port'])
            log(f"ERROR device {device_id}: {detail}")
            return device_id, False, detail
        log(f"ERROR device {device_id}: {exc}")
        return device_id, False, str(exc)
    finally:
        close_instrument(instrument)


def main():
    parser = argparse.ArgumentParser(description="Power meter acquisition loop")
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.environ.get("SCRAPER_INTERVAL", 30)),
        help="seconds between full sweeps (default 30)",
    )
    parser.add_argument(
        "--port",
        default=os.environ.get("SCRAPER_PORT", SERIAL_PORT),
        help="serial port for the RS485 bus (default from SCRAPER_PORT or COM3)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="run a single sweep and exit (used by the dashboard's self-test)",
    )
    args = parser.parse_args()

    # Effective port: CLI wins over the environment so the dashboard (or a
    # terminal) can point at COM4 without editing code when Windows
    # re-enumerates the USB converter.
    port = (args.port or SERIAL_PORT).strip() or SERIAL_PORT
    for config in devices:
        config['port'] = port

    # A stale flag from a previous run must not stop this one immediately.
    if STOP_FILE.exists():
        STOP_FILE.unlink()

    log(f"scraper starting (pid {os.getpid()}, interval {args.interval}s"
        f"{', single sweep' if args.once else ''})")
    log(f"serial port: {port} (override with --port or SCRAPER_PORT env)")

    # Fail fast when Windows has no such port: otherwise every device logs
    # the same FileNotFoundError and the sweep ends 0/13 stored.
    available = list_serial_ports()
    if port not in available:
        log(f"ERROR serial port '{port}' not available. "
            f"Found: {available if available else 'none'} — "
            f"cable unplugged, converter unpowered, or Windows re-enumerated "
            f"it (check Device Manager > Ports, re-plug the USB-RS485 "
            f"converter, then run with --port <LIVE_COM> or set SCRAPER_PORT).")
        if args.once:
            return 3
        log("waiting for the port to appear — will retry each interval "
            "(no devices polled until then)")

    pg_conn = config_db_postgresql()
    if pg_conn is None:
        log("ERROR: Gagal koneksi PostgreSQL")
        return 2

    cycles = 0
    port_missing_logged = False
    try:
        while True:
            cycles += 1
            # Re-check every cycle: cable re-plugged mid-run must resume
            # without restart, and a pulled cable must not spam 13 errors.
            if port not in list_serial_ports():
                if not port_missing_logged:
                    log(f"ERROR serial port '{port}' not available — waiting "
                        f"for it to appear (re-plug converter / fix driver).")
                    port_missing_logged = True
                else:
                    log(f"serial port '{port}' still missing — retrying next interval")
                if args.once:
                    return 3
                if wait_with_stop(args.interval):
                    log("stop requested — exiting while waiting for serial port")
                    break
                continue
            port_missing_logged = False
            pg_conn = ensure_db_connection(pg_conn)
            if pg_conn is None:
                log("ERROR: Gagal koneksi PostgreSQL -> retry next cycle")
                if args.once:
                    break
                if wait_with_stop(args.interval):
                    break
                continue
            stored = 0
            skipped = 0
            log(f"sweep {cycles} started ({len(devices)} devices)")

            for config in devices:
                if stop_requested():
                    log("stop requested — aborting sweep")
                    break
                _dev, ok, _detail = read_one_device(pg_conn, config)
                if ok:
                    stored += 1
                else:
                    skipped += 1

            log(f"sweep {cycles} done ({stored}/{len(devices)} stored, {skipped} skipped)")

            if args.once:
                log("single sweep requested — exiting")
                break
            if wait_with_stop(args.interval):
                log("stop requested — exiting after current cycle")
                break

    except KeyboardInterrupt:
        log("Loop stopped by user")
    finally:
        try:
            pg_conn.close()
        except Exception:
            pass
        if STOP_FILE.exists():
            STOP_FILE.unlink()
        log("scraper stopped, PostgreSQL connection closed")

    return 0


if __name__ == "__main__":
    sys.exit(main())

