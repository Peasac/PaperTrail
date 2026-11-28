"""Platform routes (PLAN 4.1). Owner: P1."""

from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.ratelimit import SlidingWindowLimiter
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
from app.seals.alerts import alert_schema
from app.seals.alerts import evaluate as evaluate_alerts

router = APIRouter(tags=["platform"])
log = logging.getLogger(__name__)

# failed logins per client IP, hosted mode only (PLAN.md section 11.2)
login_failures = SlidingWindowLimiter(settings.LOGIN_FAILURES_PER_MINUTE, 60)


def _check_password(request: Request, role: str, password: str | None) -> None:
    """On DEPLOY_ENV=hosted, require the role's demo password. No-op locally."""
    if not settings.hosted:
        return
    ip = request.client.host if request.client else "unknown"
    if login_failures.is_limited(ip):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed logins. Try again in a minute."
        )
    expected = settings.demo_passwords.get(role)
    if not expected or not password or not hmac.compare_digest(password, expected):
        login_failures.hit(ip)
        log.warning("failed login for role %s from %s", role, ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong password")


@router.get("/health", response_model=Health)
def health(db: Session = Depends(get_db)) -> Health:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    w = witness_ok()
    return Health(
        ok=db_ok,
        db=db_ok,
        witness=w,
        demo_mode=settings.DEMO_MODE,
        password_required=settings.hosted,
        exposure_cap_pct=settings.EXPOSURE_CAP_PCT,
    )


@router.post("/auth/login", response_model=LoginOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> LoginOut:
    _check_password(request, body.role, body.password)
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
    # time moved: run the SealChain alert engine now, not at the next 30 s tick
    raised = evaluate_alerts(db)
    return ClockChangeOut(
        **service.clock_state(), alerts_raised=[alert_schema(db, a) for a in raised]
    )


@router.get("/summary", response_model=SummaryOut)
def summary(
    _: models.User = require_role("official", "investigator", "admin"),
    db: Session = Depends(get_db),
) -> SummaryOut:
    return SummaryOut(**service.summary(db))
