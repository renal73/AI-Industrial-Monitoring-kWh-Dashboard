"""Idle-timeout guards: 15 min of silence revokes the session.

Polling GETs must never extend a session — only POST /auth/activity
(touch_session) refreshes `last_seen_at`. Uses the same FakeDB style as
test_admin_users so no Postgres is needed.
"""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import deps
from app.models import AppRole, AppSession, AppUser
from app.services import timeutil

TOKEN = "idle-test-token"


class _Q:
    def __init__(self, row):
        self._row = row

    def filter(self, *a, **k):
        return self

    def join(self, *a, **k):
        return self

    def one_or_none(self):
        return self._row


class _FakeDB:
    def __init__(self, session_row=None, user_row=None, role_row=None):
        self.session_row = session_row
        self.user_row = user_row
        self.role_row = role_row
        self.commits = 0
        self.added = None

    def query(self, model):
        if model is AppSession:
            return _Q(self.session_row)
        if model is AppUser:
            return _Q(self.user_row)
        if model is AppRole:
            return _Q(self.role_row)
        return _Q(None)

    def add(self, row):
        self.added = row

    def commit(self):
        self.commits += 1


def _rows(last_seen_ago: timedelta, expires_in: timedelta = timedelta(minutes=480)):
    now = timeutil.now_utc()
    session_row = SimpleNamespace(
        session_hash=deps._hash_token(TOKEN),
        user_id=7,
        expires_at=now + expires_in,
        created_at=now - timedelta(hours=1),
        last_seen_at=now - last_seen_ago,
        revoked_at=None,
    )
    user_row = SimpleNamespace(
        id=7,
        username="engineering",
        full_name="Duty Engineer",
        role_id=2,
        is_active=True,
    )
    role_row = SimpleNamespace(role_code="ENGINEERING")
    return session_row, user_row, role_row


def _db(last_seen_ago: timedelta, **kw) -> _FakeDB:
    s, u, r = _rows(last_seen_ago, **kw)
    return _FakeDB(session_row=s, user_row=u, role_row=r)


def _request():
    return SimpleNamespace(cookies={deps.COOKIE_NAME: TOKEN})


# ------------------------------------------------------------- current_user


def test_active_session_passes_and_polling_does_not_touch():
    db = _db(timedelta(minutes=1))
    seen_before = db.session_row.last_seen_at
    user = deps.current_user(_request(), db)
    assert user.role == "ENGINEERING"
    assert user.username == "engineering"
    # Reading (polling) must not extend the session.
    assert db.session_row.last_seen_at == seen_before
    assert db.commits == 0


def test_idle_session_is_revoked_with_401():
    db = _db(timedelta(minutes=16))
    with pytest.raises(HTTPException) as exc:
        deps.current_user(_request(), db)
    assert exc.value.status_code == 401
    assert "idle" in exc.value.detail.lower()
    assert db.session_row.revoked_at is not None
    assert db.commits >= 1


def test_absolute_expiry_still_wins_over_fresh_activity():
    db = _db(timedelta(seconds=10), expires_in=timedelta(seconds=-1))
    with pytest.raises(HTTPException) as exc:
        deps.current_user(_request(), db)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Session expired"


def test_revoked_session_stays_rejected():
    db = _db(timedelta(minutes=1))
    db.session_row.revoked_at = timeutil.now_utc()
    with pytest.raises(HTTPException):
        deps.current_user(_request(), db)


# ------------------------------------------------------------------ touch


def test_touch_updates_stale_session_but_throttles_fresh():
    db = _db(timedelta(minutes=5))
    assert deps.touch_session(db, TOKEN) is True
    assert db.commits == 1
    updated = db.session_row.last_seen_at
    assert timeutil.now_utc() - updated < timedelta(seconds=30)

    # A second heartbeat seconds later is accepted but writes nothing.
    assert deps.touch_session(db, TOKEN) is True
    assert db.session_row.last_seen_at == updated
    assert db.commits == 1


def test_touch_refuses_idle_session_and_revokes_it():
    db = _db(timedelta(minutes=20))
    assert deps.touch_session(db, TOKEN) is False
    assert db.session_row.revoked_at is not None


def test_touch_refuses_unknown_token():
    # No session row at all simulates an unknown/never-issued token: the
    # heartbeat must be rejected, never create or resurrect anything.
    s, u, r = _rows(timedelta(minutes=1))
    db = _FakeDB(session_row=None, user_row=u, role_row=r)
    assert deps.touch_session(db, "nope") is False
    assert db.commits == 0


def test_create_session_stamps_last_seen():
    db = _FakeDB()
    user = SimpleNamespace(id=9, last_login_at=None)
    token = deps.create_session(db, user)
    assert token
    assert db.added is not None
    assert db.added.last_seen_at is not None
    assert timeutil.now_utc() - db.added.last_seen_at < timedelta(seconds=30)
    assert user.last_login_at is not None
