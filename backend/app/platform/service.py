"""Platform service: users, demo login, demo clock, Command Centre summary."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock, schemas
from app.core.config import REPO_ROOT
from app.db import models
from app.seals.alerts import alert_schema, latest_alerts

CAST_PATH = REPO_ROOT / "data" / "cast.json"
CLOCK_KEY = "demo_clock"


# --------------------------------------------------------------------------- users


def user_schema(u: models.User) -> schemas.User:
    return schemas.User(
        id=str(u.id),
        code=u.code,
        display_name=u.display_name,
        role=u.role,  # type: ignore[arg-type]
        subject=u.subject,
        active=u.active,
    )


def list_users(db: Session, role: str | None = None) -> list[models.User]:
    q = select(models.User).order_by(models.User.role, models.User.code)
    if role:
        q = q.where(models.User.role == role)
    return list(db.scalars(q))


def get_user_by_code(db: Session, code: str) -> models.User | None:
    return db.scalar(select(models.User).where(models.User.code == code))


def login(db: Session, role: str, user_code: str | None) -> models.User | None:
    q = select(models.User).where(models.User.role == role, models.User.active.is_(True))
    if user_code:
        q = q.where(models.User.code == user_code)
    user = db.scalar(q.order_by(models.User.code).limit(1))
    if user is not None:
        ledger.append(db, user.id, "auth.login", "user", str(user.id), {"role": role})
    return user


# --------------------------------------------------------------------------- seed (cast)


def load_cast() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(CAST_PATH.read_text(encoding="utf-8"))
    return data


def seed_cast(db: Session) -> dict[str, int]:
    """Insert the demo cast (users, sites, rooms, exam). Idempotent by code."""
    cast = load_cast()
    added = {"users": 0, "sites": 0, "rooms": 0, "exams": 0}
    for u in cast["users"]:
        if get_user_by_code(db, u["code"]) is None:
            db.add(models.User(**u, active=True))
            added["users"] += 1
    db.flush()
    site_ids: dict[str, Any] = {}
    for s in cast["sites"]:
        site = db.scalar(select(models.Site).where(models.Site.code == s["code"]))
        if site is None:
            site = models.Site(**s)
            db.add(site)
            db.flush()
            added["sites"] += 1
        site_ids[s["code"]] = site.id
    for r in cast["rooms"]:
        exists = db.scalar(select(models.Room).where(models.Room.name == r["name"]))
        if exists is None:
            db.add(models.Room(name=r["name"], site_id=site_ids.get(r["site"])))
            added["rooms"] += 1
    e = cast["exam"]
    if db.scalar(select(models.Exam).where(models.Exam.code == e["code"])) is None:
        starts = clock.now() + timedelta(minutes=e["starts_in_minutes"])
        db.add(models.Exam(code=e["code"], name=e["name"], starts_at=starts))
        added["exams"] += 1
    db.flush()
    if any(added.values()):
        ledger.append(db, None, "platform.seed", "cast", "cast.json", added)
    return added


# --------------------------------------------------------------------------- demo clock


def load_clock(db: Session) -> None:
    """Restore the saved demo-clock offset at startup."""
    row = db.get(models.AppState, CLOCK_KEY)
    if row and "offset_seconds" in row.value:
        clock.set_offset(timedelta(seconds=float(row.value["offset_seconds"])))


def _save_clock(db: Session) -> None:
    value = {"offset_seconds": clock.offset().total_seconds()}
    row = db.get(models.AppState, CLOCK_KEY)
    if row is None:
        db.add(models.AppState(key=CLOCK_KEY, value=value))
    else:
        row.value = value


def change_clock(
    db: Session, actor_id: Any, action: str, minutes: float | None, at: datetime | None
) -> None:
    if action == "advance":
        if minutes is None:
            raise ValueError("minutes is required for advance")
        clock.advance(minutes)
    elif action == "set":
        if at is None:
            raise ValueError("at is required for set")
        clock.set_to(at)
    elif action == "reset":
        clock.reset()
    else:
        raise ValueError("action must be advance, set or reset")
    _save_clock(db)
    ledger.append(
        db,
        actor_id,
        "demo.clock",
        "clock",
        "demo",
        {
            "action": action,
            "minutes": minutes,
            "offset_minutes": round(clock.offset().total_seconds() / 60, 2),
        },
    )


def clock_state() -> dict[str, Any]:
    return {
        "now": clock.now(),
        "offset_minutes": round(clock.offset().total_seconds() / 60, 2),
    }


# --------------------------------------------------------------------------- summary


def _safe(fn: Any, *args: Any, default: Any = None) -> Any:
    """Call another module's contract function; tolerate unfinished stubs."""
    try:
        return fn(*args)
    except NotImplementedError:
        return default


def summary(db: Session) -> dict[str, Any]:
    from app.exposure.service import worst_exposure_pct
    from app.radar.service import leak_clock

    now = clock.now()
    start_of_day = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

    def count(q: Any) -> int:
        return int(db.scalar(q) or 0)

    open_alerts = select(func.count(models.Alert.id)).where(models.Alert.acknowledged_at.is_(None))
    counts = {
        "alerts_red": count(open_alerts.where(models.Alert.severity == "red")),
        "alerts_amber": count(open_alerts.where(models.Alert.severity == "amber")),
        "packets_in_transit": count(
            select(func.count(models.Packet.id)).where(models.Packet.status == "in_transit")
        ),
        "packets_opened": count(
            select(func.count(models.Packet.id)).where(models.Packet.status == "opened")
        ),
        "leaks_today": count(
            select(func.count(models.LeakItem.id)).where(
                models.LeakItem.first_seen_at >= start_of_day
            )
        ),
    }

    signed = db.scalar(
        select(models.Paper)
        .where(models.Paper.status == "signed")
        .order_by(models.Paper.created_at.desc())
        .limit(1)
    )
    worst = _safe(worst_exposure_pct, db, signed.id) if signed else None

    lc = _safe(leak_clock, db, default={}) or {}
    first_seen, first_lead = lc.get("first_seen_at"), lc.get("first_lead_at")
    rebuilt = db.scalar(
        select(models.LedgerEvent.at)
        .where(models.LedgerEvent.type == "phoenix.rebuild")
        .order_by(models.LedgerEvent.seq.desc())
        .limit(1)
    )
    end = first_lead or rebuilt
    minutes = (
        round((clock.to_utc(end) - clock.to_utc(first_seen)).total_seconds() / 60, 1)
        if first_seen and end
        else None
    )

    return {
        "now": now,
        "leak_clock": {
            "first_seen_at": first_seen,
            "first_lead_at": first_lead,
            "rebuilt_at": rebuilt,
            "minutes": minutes,
        },
        "counts": counts,
        "worst_exposure_pct": worst,
        "latest_alerts": [alert_schema(db, a) for a in latest_alerts(db, 10)],
    }
