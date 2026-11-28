"""Platform routes (PLAN 4.1). Owner: P1."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.schemas import User
from app.core.security import create_token, require_role
from app.db import models
from app.db.session import get_db
from app.ledger.service import witness_ok
from app.platform import service
from app.platform.schemas import (
    ClockChangeOut,
    ClockIn,
    ClockOut,
    Health,
    LoginIn,
    LoginOut,
    SummaryOut,
)

router = APIRouter(tags=["platform"])


@router.get("/health", response_model=Health)
def health(db: Session = Depends(get_db)) -> Health:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    w = witness_ok()
    return Health(ok=db_ok, db=db_ok, witness=w, demo_mode=settings.DEMO_MODE)


@router.post("/auth/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> LoginOut:
    user = service.login(db, body.role, body.user_code)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active user with that role/code")
    return LoginOut(access_token=create_token(user), user=service.user_schema(user))


@router.get("/users", response_model=list[User])
def users(
    role: str | None = None,
    _: models.User = require_role(),
    db: Session = Depends(get_db),
) -> list[User]:
    return [service.user_schema(u) for u in service.list_users(db, role)]


@router.get("/users/{code}", response_model=User)
def user(code: str, _: models.User = require_role(), db: Session = Depends(get_db)) -> User:
    u = service.get_user_by_code(db, code)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"User {code} not found")
    return service.user_schema(u)


@router.get("/demo/clock", response_model=ClockOut)
def get_clock(_: models.User = require_role()) -> ClockOut:
    return ClockOut(**service.clock_state(), demo_mode=settings.DEMO_MODE)


@router.post("/demo/clock", response_model=ClockChangeOut)
def set_clock(
    body: ClockIn,
    user: models.User = require_role("admin"),
    db: Session = Depends(get_db),
) -> ClockChangeOut:
    if not settings.DEMO_MODE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Demo clock is disabled (DEMO_MODE=false)")
    try:
        service.change_clock(db, user.id, body.action, body.minutes, body.at)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    # The SealChain alert engine runs here once it lands (SealChain PR).
    return ClockChangeOut(**service.clock_state(), alerts_raised=[])


@router.get("/summary", response_model=SummaryOut)
def summary(
    _: models.User = require_role("official", "investigator", "admin"),
    db: Session = Depends(get_db),
) -> SummaryOut:
    return SummaryOut(**service.summary(db))
