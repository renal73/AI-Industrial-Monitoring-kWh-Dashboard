"""
Application settings.

Values come from environment variables (or a local `.env`); nothing secret is
hard-coded here. The defaults match the verified acquisition host: PostgreSQL on
port 5433 (5432 rejects the same password), timezone Asia/Jakarta.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", REPO_ROOT / "services" / "api" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "AI Industrial Operations Analyst API"
    api_prefix: str = "/api/v1"

    # --- database -----------------------------------------------------------
    # The acquisition host runs PostgreSQL 18 on 5433 with the database
    # `power_monitoring` (verified), and `power_meter.device_id` is text.
    database_url: str = (
        "postgresql+psycopg2://postgres:0000@localhost:5433/power_monitoring"
    )
    db_pool_size: int = 5
    db_max_overflow: int = 5

    # --- session / security -------------------------------------------------
    session_secret: str = "dev-only-change-me"
    session_cookie: str = "ioa_session"
    session_ttl_minutes: int = 480
    # Sliding idle window: minutes of silence (no POST /auth/activity
    # heartbeat) before the session is revoked, even while the dashboard
    # keeps polling. Polling GETs never refresh it — only real operator
    # interaction does.
    session_idle_timeout_minutes: int = 15
    session_cookie_secure: bool = False
    # Origins allowed to call the API with credentials. `next dev`/`start` picks a
    # port per environment, so every host/port this project is served from is
    # listed. A missing origin makes the browser discard a *successful* login
    # response, which surfaces as "login failed" with a 200 in the API log.
    #
    # Host name matters for cookies: `localhost` and `127.0.0.1` are different
    # sites, so the dashboard and NEXT_PUBLIC_API_URL must agree on one of them.
    allowed_origins: str = (
        "http://localhost:3100,http://127.0.0.1:3100,"
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:3230,http://127.0.0.1:3230"
    )

    # --- time ---------------------------------------------------------------
    # Stored `times` is `timestamp without time zone` written in local time.
    db_timezone: str = "Asia/Jakarta"
    display_timezone: str = "Asia/Jakarta"

    # --- acquisition cadence (verified: ~45 s between samples) --------------
    expected_interval_seconds: int = 45
    online_max_age_seconds: int = 120
    delayed_max_age_seconds: int = 300

    # --- ingest watchdog (INGEST-STALE alarm) ---------------------------------
    # Data age that raises an alarm when power_meter/safety stop growing.
    ingest_warn_seconds: int = 300
    ingest_critical_seconds: int = 900

    # --- backup / export ----------------------------------------------------
    backup_dir: str = r"E:\PowerMeterBackups"
    backup_retention_days: int = 30
    backup_retention_files: int = 14
    pg_dump_bin: str = ""  # auto-detected from Program Files when empty
    export_dir: str = r"E:\PowerMeterExports"
    export_retention_days: int = 14
    export_max_rows: int = 1_000_000
    export_confirm_rows: int = 250_000

    # --- scraper ------------------------------------------------------------
    # Interpreter used to run Scripting/main.py. It needs the acquisition
    # dependencies (minimalmodbus, pyserial, psycopg2), which the API venv does not
    # have. Empty means "python on PATH".
    scraper_python: str = ""

    # --- signed AHU bridge ---------------------------------------------------
    # Set IOA_INTERNAL_TOKEN to the same random value in both projects. This is
    # server-to-server only; it is never sent to a browser.
    ahu_api_url: str = "http://127.0.0.1:8000"
    ioa_internal_token: str = ""

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def backup_path(self) -> Path:
        return Path(self.backup_dir)

    @property
    def export_path(self) -> Path:
        return Path(self.export_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
