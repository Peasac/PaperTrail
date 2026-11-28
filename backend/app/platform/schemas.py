"""Platform request/response models (PLAN section 4.1)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.core.schemas import Alert, Role, User, UtcDatetime


class Health(BaseModel):
    ok: bool
    db: bool
    witness: bool
    demo_mode: bool
    password_required: bool  # true when DEPLOY_ENV=hosted (login screen shows a password field)
    exposure_cap_pct: float = 35  # ExposureGuard's cap, so screens show the live setting


class LoginIn(BaseModel):
    role: Role
    user_code: str | None = None
    password: str | None = None  # required when DEPLOY_ENV=hosted (PLAN.md section 11.2)


class LoginOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: User


class ClockOut(BaseModel):
    now: UtcDatetime
    offset_minutes: float
    demo_mode: bool


class ClockIn(BaseModel):
    action: Literal["advance", "set", "reset"]
    minutes: float | None = None
    at: UtcDatetime | None = None


class ClockChangeOut(BaseModel):
    now: UtcDatetime
    offset_minutes: float
    alerts_raised: list[Alert]


class LeakClock(BaseModel):
    first_seen_at: UtcDatetime | None = None
    first_lead_at: UtcDatetime | None = None
    rebuilt_at: UtcDatetime | None = None
    minutes: float | None = None


class Counts(BaseModel):
    alerts_red: int
    alerts_amber: int
    packets_in_transit: int
    packets_opened: int
    leaks_today: int


class SummaryOut(BaseModel):
    now: UtcDatetime
    leak_clock: LeakClock
    counts: Counts
    worst_exposure_pct: float | None = None
    latest_alerts: list[Alert]
