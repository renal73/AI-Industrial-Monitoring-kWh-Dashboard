"""
Session and role dependencies.

Sessions are opaque random tokens stored hashed in `app_sessions` and delivered as
an HttpOnly, SameSite=Lax cookie. Every write endpoint depends on `require_roles`,
so role enforcement lives in the API — not in the Next.js UI (PRD §4, FR-002).

Idle timeout: `last_seen_at` is refreshed ONLY by explicit operator interaction
(POST /auth/activity, throttled server-side). The dashboard's 30 s polling GETs
never touch it, so silence really means the operator walked away — after
`session_idle_timeout_minutes` (default 15) the session is revoked and every
request answers 401 until the operator signs in again.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import AppRole, AppSession, AppUser
from app.services import timeutil

COOKIE_NAME = settings.session_cookie


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: AppUser) -> str:
    token = secrets.token_urlsafe(32)
    now = timeutil.now_utc()
    db.add(
        AppSession(
            session_hash=_hash_token(token),
            user_id=user.id,
            expires_at=now + timedelta(minutes=settings.session_ttl_minutes),
            last_seen_at=now,
        )
    )
    user.last_login_at = now
    db.commit()
    return token


def idle_timeout() -> timedelta:
    """Max silence before a session counts as abandoned (sliding window)."""
    return timedelta(minutes=settings.session_idle_timeout_minutes)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None or not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def is_idle_expired(last_seen_at: datetime | None, now: datetime | None = None) -> bool:
    """True when the operator has been silent longer than the idle window."""
    seen = _as_utc(last_seen_at)
    if seen is None:
        return False
    ref = now or timeutil.now_utc()
    return (ref - seen) > idle_timeout()


def touch_session(db: Session, token: str, min_interval_seconds: int = 60) -> bool:
    """Record explicit operator interaction on a session.

    Returns False (and revokes when idle-timed-out) when the session is
    unknown, revoked, absolutely expired, or silent past the idle window —
    a heartbeat must never resurrect a dead session. Writes are throttled to
    one per `min_interval_seconds` so per-keystroke heartbeats stay cheap.
    """
    row = (
        db.query(AppSession)
        .filter(AppSession.session_hash == _hash_token(token))
        .one_or_none()
    )
    if row is None or row.revoked_at is not None:
        return False
    now = timeutil.now_utc()
    if row.expires_at <= now:
        return False
    seen = _as_utc(row.last_seen_at)
    if seen is not None:
        if (now - seen) > idle_timeout():
            row.revoked_at = now
            db.commit()
            return False
        if (now - seen).total_seconds() < min_interval_seconds:
            return True
    row.last_seen_at = now
    db.commit()
    return True


def revoke_session(db: Session, token: str) -> None:
    row = (
        db.query(AppSession)
        .filter(AppSession.session_hash == _hash_token(token))
        .one_or_none()
    )
    if row and row.revoked_at is None:
        row.revoked_at = timeutil.now_utc()
        db.commit()


class CurrentUser:
    def __init__(self, user: AppUser, role: str):
        self.id = user.id
        self.username = user.username
        self.full_name = user.full_name
        self.role = role

    @property
    def roles(self) -> list[str]:
        return [self.role]


def current_user(
    request: Request, db: Session = Depends(get_db)
) -> CurrentUser:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    row = (
        db.query(AppSession)
        .filter(AppSession.session_hash == _hash_token(token))
        .one_or_none()
    )
    if row is None or row.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session not valid"
        )
    if row.expires_at <= timeutil.now_utc():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired"
        )
    # Sliding idle window: polling GETs never refresh `last_seen_at`, so this
    # fires only when the operator really walked away. Revoke on the spot so
    # the token cannot be replayed after the idle logout.
    if is_idle_expired(row.last_seen_at):
        row.revoked_at = timeutil.now_utc()
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session idle too long"
        )
    user = db.query(AppUser).filter(AppUser.id == row.user_id).one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive"
        )
    role = db.query(AppRole).filter(AppRole.id == user.role_id).one_or_none()
    return CurrentUser(user, role.role_code if role else "VIEWER")


def require_roles(*allowed: str):
    """Dependency factory: 403 unless the session role is listed."""

    def dependency(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if allowed and user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {user.role} may not perform this action",
            )
        return user

    return dependency


# Read-only access for every signed-in role.
reader = current_user
# Mutating operations.
operator = require_roles("ADMIN", "ENGINEERING")
admin = require_roles("ADMIN")
