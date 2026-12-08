"""
Time handling.

`power_meter.times` and `safety.times` are `timestamp without time zone` holding
*local* wall-clock time (verified: `now()` and `max(times)` differ by ~28 s, and
the server runs Asia/Bangkok = WIB+0). The API therefore attaches the configured
zone explicitly and serialises UTC with a `Z` suffix, which is exactly what the
Next.js `fmtDateTime` helper expects.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings

DB_TZ = ZoneInfo(settings.db_timezone)
DISPLAY_TZ = ZoneInfo(settings.display_timezone)


def as_utc(value: datetime | None) -> datetime | None:
    """Attach the database zone to a naive timestamp and return UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=DB_TZ)
    return value.astimezone(timezone.utc)


def to_db_local(value: datetime | None) -> datetime | None:
    """Convert an aware datetime into the naive local value stored in the DB."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(DB_TZ).replace(tzinfo=None)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_db_local() -> datetime:
    return to_db_local(now_utc())


def age_seconds(db_local_time: datetime | None, reference: datetime | None = None) -> int:
    """Seconds between a stored local timestamp and now."""
    if db_local_time is None:
        return 0
    ref = to_db_local(reference or now_utc())
    return max(0, int((ref - db_local_time).total_seconds()))


def bucket_floor(db_local_time: datetime, seconds: int) -> datetime:
    """Floor a timestamp to a bucket boundary (used for 5-minute alignment)."""
    epoch = datetime(1970, 1, 1)
    delta = (db_local_time - epoch).total_seconds()
    floored = int(delta // seconds) * seconds
    return epoch + timedelta(seconds=floored)
