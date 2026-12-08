"""Tests for the ingest watchdog (INGEST-STALE plant alarm)."""
from __future__ import annotations

from datetime import timedelta

from app.services import ingest_watch, timeutil


class _FakeQuery:
    def __init__(self, rows: list):
        self._rows = rows

    def filter(self, *a, **k):
        return self

    def order_by(self, *a, **k):
        return self

    def limit(self, *a, **k):
        return self

    def all(self):
        return self._rows

    def one_or_none(self):
        return self._rows[0] if self._rows else None

    def count(self):
        return len(self._rows)


class _EventQuery:
    def __init__(self, events: list):
        self._events = events
        self._key = None

    def filter(self, expr, *a, **k):
        try:
            right = getattr(expr, "right", None)
            val = getattr(right, "value", None)
            if val is None:
                val = getattr(right, "effective_value", None)
            self._key = val
        except Exception:
            pass
        return self

    def one_or_none(self):
        for e in self._events:
            if getattr(e, "deduplication_key", None) == self._key:
                return e
        return None

    def count(self):
        return len(self._events)


class FakeDB:
    def __init__(self, max_times, devices, rule):
        self._max = max_times
        self._devices = {d.slug: d for d in devices}
        self._rule = rule
        self.events: list = []
        self.committed = False

    def execute(self, stmt, *a, **k):
        class R:
            def scalar(inner_self):
                return self._max
        return R()

    def query(self, model):
        from app.models import AlarmEvent, AlarmRule, PanelDevice

        if model is AlarmRule:
            return _FakeQuery([self._rule] if self._rule else [])
        if model is PanelDevice:
            return _FakeQuery(list(self._devices.values()))
        if model is AlarmEvent:
            return _EventQuery(self.events)
        return _FakeQuery([])

    def add(self, e):
        self.events.append(e)

    def commit(self):
        self.committed = True

    def refresh(self, e):
        return None

    def begin_nested(self):
        from contextlib import nullcontext

        return nullcontext()


class Dev:
    def __init__(self, slug, device_id):
        self.slug = slug
        self.device_id = device_id


class Rule:
    rule_code = "INGEST-STALE"
    warning_value = 300.0
    critical_value = 900.0
    hysteresis = 60.0
    version = 1
    id = 99


def test_ingest_status_reports_ages():
    now = timeutil.now_db_local()
    db = FakeDB(now - timedelta(seconds=10097), [], Rule())
    st = ingest_watch.ingest_status(db)
    assert st["power_meter"]["age_seconds"] >= 10097
    assert st["safety"]["age_seconds"] >= 10097


def test_evaluate_ingest_opens_critical_event():
    now = timeutil.now_db_local()
    db = FakeDB(
        now - timedelta(seconds=10100),
        [Dev("lvmdp", 20), Dev("neutral-ground", 22)],
        Rule(),
    )
    out = ingest_watch.evaluate_ingest(db)
    assert out["opened"] == 2
    assert all(e.severity == "critical" for e in db.events)
    assert all(e.rule_code == "INGEST-STALE" for e in db.events)
