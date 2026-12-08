"""Admin user management (ARCH §5.5, §7.5).

ADMIN only. Soft-deactivate is the primary removal action
(`is_active=false`, login refused, history intact); hard-delete is a
separate danger-zone action that removes the row after clearing sessions
and detaching audit attribution (username kept in the audit row).
"""
from __future__ import annotations

from app.core.security import hash_password  # noqa: F401 - re-exported for routes
from app.models import AppRole, AppSession, AppUser, AuditLog

VALID_ROLES = ("ADMIN", "ENGINEERING", "VIEWER")


def normalize_username(raw: str) -> str:
    return (raw or "").strip().lower()


def validate_new_user(username: str, password: str, role: str) -> str | None:
    """Return an error message, or None when the payload is acceptable."""
    if not username:
        return "Username is required."
    if len(username) > 60:
        return "Username is too long (max 60)."
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if len(password) > 200:
        return "Password is too long (max 200)."
    if role not in VALID_ROLES:
        return f"Role must be one of {', '.join(VALID_ROLES)}."
    return None


def active_admin_count(db) -> int:
    """Number of active ADMIN users (used for last-admin guards)."""
    return (
        db.query(AppUser)
        .join(AppRole, AppRole.id == AppUser.role_id)
        .filter(AppRole.role_code == "ADMIN", AppUser.is_active.is_(True))
        .count()
    )


def role_of(db, user: AppUser) -> str:
    role = db.query(AppRole).filter(AppRole.id == user.role_id).one_or_none()
    return role.role_code if role else "VIEWER"


def to_dto(db, user: AppUser) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "role": role_of(db, user),
        "is_active": bool(user.is_active),
        "last_login_at": user.last_login_at,
        "created_at": user.created_at,
    }


def detach_user(db, target: AppUser) -> None:
    """Clear sessions + detach audit FK before a hard delete."""
    db.query(AppSession).filter(AppSession.user_id == target.id).delete(
        synchronize_session=False
    )
    for row in db.query(AuditLog).filter(AuditLog.actor_user_id == target.id).all():
        row.actor_user_id = None
        if not row.actor_username:
            row.actor_username = target.username
