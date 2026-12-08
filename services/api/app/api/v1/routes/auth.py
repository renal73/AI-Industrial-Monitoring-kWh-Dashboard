"""Authentication: login, logout, current user."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import (
    COOKIE_NAME,
    CurrentUser,
    create_session,
    current_user,
    revoke_session,
    touch_session,
)
from app.core.security import verify_password
from app.db.session import get_db
from app.models import AppRole, AppUser
from app.schemas.monitoring import Role

router = APIRouter(tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class MeResponse(BaseModel):
    username: str
    full_name: str
    role: Role


@router.post("/auth/login", response_model=MeResponse)
def login(
    payload: LoginRequest, response: Response, db: Session = Depends(get_db)
) -> MeResponse:
    user = (
        db.query(AppUser)
        .filter(AppUser.username == payload.username.strip().lower())
        .one_or_none()
    )
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
        )

    token = create_session(db, user)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )
    role = db.query(AppRole).filter(AppRole.id == user.role_id).one()
    return MeResponse(
        username=user.username, full_name=user.full_name, role=role.role_code
    )


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """Revoke the stored session and clear the cookie."""
    token = request.cookies.get(COOKIE_NAME)
    if token:
        revoke_session(db, token)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@router.post("/auth/activity")
def activity(
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(current_user),  # noqa: ARG001 - auth gate + idle check
) -> dict:
    """Heartbeat for real operator interaction (click/type/touch/scroll).

    The frontend sends this at most once a minute while the operator is
    active. Dashboard polling GETs deliberately never touch the session, so
    `last_seen_at` measures genuine activity — silence past the idle window
    revokes the session even while polling continues.
    """
    token = request.cookies.get(COOKIE_NAME)
    if not token or not touch_session(db, token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session not valid"
        )
    return {"ok": True}


@router.get("/auth/me", response_model=MeResponse)
def me(user: CurrentUser = Depends(current_user)) -> MeResponse:
    return MeResponse(
        username=user.username,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
    )

