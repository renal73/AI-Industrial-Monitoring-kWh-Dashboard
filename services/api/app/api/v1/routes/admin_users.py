"""Admin user management (ARCH 5.5, 7.5).

ADMIN only. Primary removal is soft-deactivate (`is_active=false`, login
refused, history intact, can be reactivated). Hard delete is a separate
danger-zone action.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, admin
from app.db.session import get_db
from app.models import AppRole, AppUser, AuditLog
from app.services import users as user_service

router = APIRouter(prefix="/admin/users", tags=["admin:users"])


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
    last_login_at: str | None = None
    created_at: str | None = None


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=200)
    role: str = Field(default="VIEWER", max_length=20)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    role: str | None = Field(default=None, max_length=20)
    password: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None


def _dto(db: Session, user: AppUser) -> dict:
    row = user_service.to_dto(db, user)
    out = dict(row)
    out["last_login_at"] = row["last_login_at"].isoformat() if row["last_login_at"] else None
    out["created_at"] = row["created_at"].isoformat() if row["created_at"] else None
    return out


def _audit(db: Session, request: Request, user: CurrentUser, action: str,
           target: AppUser, detail: dict | None = None) -> None:
    db.add(AuditLog(
        actor_user_id=user.id, actor_username=user.username, action=action,
        resource_type="app_user", resource_id=target.username,
        detail_json={"target_id": target.id, **(detail or {})},
        source_ip=request.client.host if request.client else None,
    ))
    db.commit()


@router.get("", response_model=list[UserOut])
def list_users(
    _user: CurrentUser = Depends(admin), db: Session = Depends(get_db)
) -> list[dict]:
    rows = db.query(AppUser).order_by(AppUser.username.asc()).all()
    return [_dto(db, r) for r in rows]


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate, request: Request,
    user: CurrentUser = Depends(admin), db: Session = Depends(get_db),
) -> dict:
    username = user_service.normalize_username(payload.username)
    err = user_service.validate_new_user(username, payload.password, payload.role)
    if err:
        raise HTTPException(status_code=400, detail=err)
    if db.query(AppUser).filter(AppUser.username == username).one_or_none():
        raise HTTPException(status_code=409, detail=f"Username {username!r} exists")
    role = db.query(AppRole).filter(AppRole.role_code == payload.role).one_or_none()
    if role is None:
        raise HTTPException(status_code=400, detail=f"Unknown role {payload.role!r}")
    target = AppUser(
        username=username, full_name=payload.full_name.strip(),
        password_hash=user_service.hash_password(payload.password),
        role_id=role.id, is_active=True,
    )
    db.add(target)
    db.commit()
    db.refresh(target)
    _audit(db, request, user, "user.create", target, {"role": payload.role})
    return _dto(db, target)

@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int, payload: UserUpdate, request: Request,
    user: CurrentUser = Depends(admin), db: Session = Depends(get_db),
) -> dict:
    target = db.query(AppUser).filter(AppUser.id == user_id).one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=f"Unknown user id {user_id}")
    changes: dict = {}
    current_role = user_service.role_of(db, target)

    if payload.role is not None and payload.role != current_role:
        if payload.role not in user_service.VALID_ROLES:
            raise HTTPException(status_code=400, detail="Bad role")
        if (current_role == "ADMIN" and bool(target.is_active)
                and user_service.active_admin_count(db) <= 1):
            raise HTTPException(status_code=400, detail="No demote last ADMIN")
        role_row = db.query(AppRole).filter(AppRole.role_code == payload.role).one_or_none()
        if role_row is None:
            raise HTTPException(status_code=400, detail="Unknown role")
        target.role_id = role_row.id
        changes["role"] = {"from": current_role, "to": payload.role}

    if payload.full_name is not None:
        name = payload.full_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Full name empty")
        if name != target.full_name:
            changes["full_name"] = {"from": target.full_name, "to": name}
            target.full_name = name

    if payload.password is not None:
        if len(payload.password) < 8 or len(payload.password) > 200:
            raise HTTPException(status_code=400, detail="Bad password length")
        target.password_hash = user_service.hash_password(payload.password)
        changes["password"] = "reset"

    if payload.is_active is not None and bool(payload.is_active) != bool(target.is_active):
        if target.id == user.id and payload.is_active is False:
            raise HTTPException(status_code=400, detail="No self-deactivate")
        if (current_role == "ADMIN" and bool(target.is_active)
                and payload.is_active is False
                and user_service.active_admin_count(db) <= 1):
            raise HTTPException(status_code=400, detail="No deactivate last ADMIN")
        target.is_active = bool(payload.is_active)
        changes["is_active"] = {"from": not payload.is_active, "to": bool(payload.is_active)}

    if not changes:
        return _dto(db, target)
    db.commit()
    db.refresh(target)
    only = set(changes) == {"is_active"}
    if only and changes["is_active"]["to"] is False:
        action = "user.deactivate"
    elif only and changes["is_active"]["to"] is True:
        action = "user.reactivate"
    elif set(changes) == {"password"}:
        action = "user.reset_password"
    else:
        action = "user.update"
    _audit(db, request, user, action, target, changes)
    return _dto(db, target)


@router.delete("/{user_id}")
def hard_delete_user(
    user_id: int, request: Request,
    user: CurrentUser = Depends(admin), db: Session = Depends(get_db),
) -> dict:
    target = db.query(AppUser).filter(AppUser.id == user_id).one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=f"Unknown user id {user_id}")
    if target.id == user.id:
        raise HTTPException(status_code=400, detail="No self hard-delete")
    if (user_service.role_of(db, target) == "ADMIN" and bool(target.is_active)
            and user_service.active_admin_count(db) <= 1):
        raise HTTPException(status_code=400, detail="No delete last ADMIN")
    username = target.username
    target_id = target.id
    user_service.detach_user(db, target)
    db.delete(target)
    db.commit()
    db.add(AuditLog(
        actor_user_id=user.id, actor_username=user.username,
        action="user.delete_hard", resource_type="app_user", resource_id=username,
        detail_json={"target_id": target_id, "mode": "hard-delete"},
        source_ip=request.client.host if request.client else None,
    ))
    db.commit()
    return {"ok": True, "id": target_id, "username": username}

