"""Admin user management guards (pure service + route-level rules).

Uses the same FakeDB style as test_ingest_watch so no Postgres is needed.
"""
from __future__ import annotations

from app.services import users


def test_normalize_username_lower_strip():
    assert users.normalize_username("  Admin2 ") == "admin2"
    assert users.normalize_username("") == ""


def test_validate_new_user_rules():
    assert users.validate_new_user("", "password123", "VIEWER") is not None
    assert users.validate_new_user("a" * 61, "password123", "VIEWER") is not None
    assert users.validate_new_user("baru", "short", "VIEWER") is not None
    assert users.validate_new_user("baru", "password123", "BOSS") is not None
    assert users.validate_new_user("baru", "password123", "ENGINEERING") is None


def test_password_roundtrip_argon2id():
    digest = users.hash_password("Str0ng-Pass!")
    assert digest != "Str0ng-Pass!"
    from app.core.security import verify_password

    assert verify_password("Str0ng-Pass!", digest) is True
    assert verify_password("wrong", digest) is False


class _Role:
    def __init__(self, code):
        self.role_code = code


class _User:
    def __init__(self, uid, username, role, active=True):
        self.id = uid
        self.username = username
        self.full_name = username
        self.role_id = {"ADMIN": 1, "ENGINEERING": 2, "VIEWER": 3}[role]
        self.is_active = active
        self.last_login_at = None
        self.created_at = None


class _Q:
    def __init__(self, rows):
        self._rows = list(rows)

    def filter(self, *a, **k):
        return self

    def join(self, *a, **k):
        return self

    def order_by(self, *a, **k):
        return self

    def all(self):
        return self._rows

    def one_or_none(self):
        return self._rows[0] if self._rows else None

    def count(self):
        return len(self._rows)


class _AdminCountQ(_Q):
    """Mimics `.join().filter(ADMIN, active).count()` returning only admins."""

    def join(self, *a, **k):
        return self

    def filter(self, *a, **k):
        admins = [r for r in self._rows if getattr(r, "role_id", 0) == 1]
        active = [r for r in admins if getattr(r, "is_active", True)]
        out = _Q(active)
        out._count = len(active)
        return out

    def count(self):
        return getattr(self, "_count", len(
            [r for r in self._rows if getattr(r, "role_id", 0) == 1]
        ))


class _FakeDB:
    def __init__(self, all_users):
        self._users = list(all_users)

    def query(self, model):
        from app.models import AppRole, AppUser

        if model is AppUser:
            return _AdminCountQ(self._users)
        if model is AppRole:
            return _Q([_Role("ADMIN"), _Role("ENGINEERING"), _Role("VIEWER")])
        return _Q([])


def test_active_admin_count_and_role_of():
    db = _FakeDB([_User(1, "admin", "ADMIN"), _User(2, "eng", "ENGINEERING")])
    assert users.active_admin_count(db) == 1
    assert users.role_of(db, db._users[1]) in ("ADMIN", "ENGINEERING", "VIEWER")
    assert users.to_dto(db, db._users[1])["username"] == "eng"
