"""HMAC bridge authentication shared with the AHU monitoring project."""
from __future__ import annotations

from app.core import internal_auth


def test_signed_request_is_accepted_only_on_its_path(monkeypatch) -> None:
    monkeypatch.setenv("IOA_INTERNAL_TOKEN", "unit-test-token")
    path = "/api/scraper/start"
    body = b'{"intervalSeconds":60}'
    headers = internal_auth.sign("POST", path, body)
    assert headers is not None
    assert internal_auth.verify(headers, "POST", path, body)
    assert not internal_auth.verify(headers, "POST", path, body + b" ")
    assert not internal_auth.verify(headers, "POST", "/api/scraper/stop", body)


def test_missing_secret_disables_the_bridge(monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.delenv("IOA_INTERNAL_TOKEN", raising=False)
    monkeypatch.setattr(settings, "ioa_internal_token", "")
    assert not internal_auth.configured()
    assert internal_auth.sign("GET", "/api/scraper/status") is None


def test_ingest_snapshot_uses_naive_db_time_for_age() -> None:
    from datetime import timedelta

    from app.api.v1.routes import internal
    from app.services import timeutil

    class Result:
        def __init__(self, value):
            self._value = value

        def scalar(self):
            return self._value

    class FakeDB:
        def __init__(self, value):
            self._value = value

        def execute(self, _stmt):
            return Result(self._value)

    old = timeutil.now_db_local() - timedelta(seconds=412)
    snapshot = internal._ingest_snapshot(FakeDB(old))
    assert snapshot["age_seconds"] >= 412
    assert snapshot["last_data_at"].endswith("Z")
