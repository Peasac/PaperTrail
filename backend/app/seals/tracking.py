"""Driver tracking between scans.

A trip opens when a driver (role controller) scans a packet out at a checkpoint whose
next checkpoint is at another site, and closes at the packet's next scan. While it is
open the driver's phone (scanner trip mode, or scripts/drive.py) reports its position.
Three checks run with the SealChain alert engine:

  vehicle_stopped  no movement beyond STOP_RADIUS_M for STOP_MINUTES, away from the
                   destination (amber)
  off_route        a position more than OFF_ROUTE_M from the straight line between the
                   two checkpoints (red; we hold no road map, so the corridor is wide)
  tracking_lost    the phone was reporting and has been silent for LOST_MINUTES (amber)

Each batch of positions writes one ledger event (seals.track) with a hash of the points.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.db import models
from app.seals import geo

STOP_RADIUS_M = 200.0
STOP_MINUTES = 15
OFF_ROUTE_M = 2500.0
LOST_MINUTES = 10
NEAR_DEST_M = 400.0
FUTURE_SLACK = timedelta(minutes=2)


@dataclass
class Fix:
    lat: float
    lng: float
    accuracy_m: float
    at: datetime | None = None


def _cps(db: Session, packet_id: str) -> list[models.RouteCheckpoint]:
    from app.seals.service import checkpoints_of

    return checkpoints_of(db, packet_id)


def active_trip(db: Session, packet_id: str) -> models.Trip | None:
    return db.scalar(
        select(models.Trip).where(
            models.Trip.packet_id == packet_id, models.Trip.status == "active"
        )
    )


def on_scan(
    db: Session,
    user: models.User,
    packet: models.Packet,
    cp: models.RouteCheckpoint,
    at: datetime,
) -> None:
    """Called for every matched seal scan: close the packet's open trip, and open a new
    one when a driver scans it out towards another site."""
    t = active_trip(db, packet.id)
    if t is not None and t.from_checkpoint_id != cp.id:
        t.status = "ended"
        t.ended_at = at
        ledger.append(
            db,
            user.id,
            "seals.trip_end",
            "packet",
            packet.id,
            {"trip": str(t.id), "checkpoint_seq": cp.seq},
        )
        t = None
    if t is not None or user.role != "controller" or cp.kind != "handoff":
        return
    nxt = next((c for c in _cps(db, packet.id) if c.seq > cp.seq), None)
    if nxt is None or nxt.site_id == cp.site_id:
        return
    trip = models.Trip(
        packet_id=packet.id,
        driver_id=user.id,
        from_checkpoint_id=cp.id,
        to_checkpoint_id=nxt.id,
        started_at=at,
        status="active",
    )
    db.add(trip)
    db.flush()
    ledger.append(
        db,
        user.id,
        "seals.trip_start",
        "packet",
        packet.id,
        {"trip": str(trip.id), "from_seq": cp.seq, "to_seq": nxt.seq},
    )


def add_pings(
    db: Session, user: models.User, fixes: list[Fix], packet_ids: list[str] | None = None
) -> list[models.Trip]:
    """Attach positions to the driver's open trips: the packets in the van (packet_ids),
    or every open trip when not given. Device times in the future become server time."""
    q = select(models.Trip).where(models.Trip.driver_id == user.id, models.Trip.status == "active")
    if packet_ids:
        q = q.where(models.Trip.packet_id.in_(packet_ids))
    trips = list(db.scalars(q))
    if not trips or not fixes:
        return trips
    now = clock.now()
    points = []
    for f in fixes:
        at = clock.to_utc(f.at) if f.at is not None else now
        if at > clock.to_utc(now) + FUTURE_SLACK:
            at = now
        points.append((at, f))
    points.sort(key=lambda p: p[0])
    digest = hashlib.sha256(
        json.dumps(
            [[p[0].isoformat(), round(p[1].lat, 6), round(p[1].lng, 6)] for p in points]
        ).encode()
    ).hexdigest()
    for t in trips:
        for at, f in points:
            db.add(
                models.TripPing(
                    trip_id=t.id,
                    at=at,
                    lat=f.lat,
                    lng=f.lng,
                    accuracy_m=f.accuracy_m,
                    server_time=now,
                )
            )
        db.flush()
        ledger.append(
            db,
            user.id,
            "seals.track",
            "packet",
            t.packet_id,
            {"trip": str(t.id), "points": len(points), "hash": digest},
        )
    return trips


def pings(db: Session, trip_id: uuid.UUID) -> list[models.TripPing]:
    return list(
        db.scalars(
            select(models.TripPing)
            .where(models.TripPing.trip_id == trip_id)
            .order_by(models.TripPing.at)
        )
    )


def _offset_m(lat: float, lng: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    """Metres from a point to the segment a-b (local flat projection; fine at city scale)."""
    k = 111_320.0
    c = math.cos(math.radians((a[0] + b[0]) / 2))
    ax, ay = a[1] * k * c, a[0] * k
    bx, by = b[1] * k * c, b[0] * k
    px, py = lng * k * c, lat * k
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + u * dx), py - (ay + u * dy))


def ends(db: Session, t: models.Trip) -> tuple[models.RouteCheckpoint, models.RouteCheckpoint]:
    a = db.get(models.RouteCheckpoint, t.from_checkpoint_id)
    b = db.get(models.RouteCheckpoint, t.to_checkpoint_id)
    assert a is not None and b is not None
    return a, b


def state(db: Session, t: models.Trip, now: datetime | None = None) -> dict[str, Any]:
    """Where the trip stands: moving, stopped, off route, silent, not tracked, arrived."""
    now = clock.to_utc(now or clock.now())
    ps = pings(db, t.id)
    a, b = ends(db, t)
    out: dict[str, Any] = {
        "pings": ps,
        "stopped_since": None,
        "off_route_at": None,
        "off_route_m": None,
        "silent_min": None,
        "state": "ended" if t.status == "ended" else ("not_tracked" if not ps else "moving"),
    }
    for p in ps:
        off = _offset_m(p.lat, p.lng, (a.lat, a.lng), (b.lat, b.lng))
        if off > OFF_ROUTE_M:
            out["off_route_at"], out["off_route_m"] = p, off
            break
    if not ps or t.status == "ended":
        return out
    last = ps[-1]
    silent = (now - clock.to_utc(last.at)).total_seconds() / 60
    out["silent_min"] = silent
    # walk back while still within the stop radius of the last fix
    first = last
    for p in reversed(ps):
        if geo.haversine_m(p.lat, p.lng, last.lat, last.lng) > STOP_RADIUS_M:
            break
        first = p
    still = (clock.to_utc(last.at) - clock.to_utc(first.at)).total_seconds() / 60
    near = geo.haversine_m(last.lat, last.lng, b.lat, b.lng) <= NEAR_DEST_M
    if still >= STOP_MINUTES and not near:
        out["stopped_since"] = first
        out["state"] = "stopped"
    if out["off_route_at"] is not None:
        out["state"] = "off_route"
    if silent >= LOST_MINUTES:
        out["state"] = "silent"
    return out


def _same_stop(db: Session, t: models.Trip, first: models.TripPing) -> bool:
    """Already alerted for this stop? (one alert per stop, until the van moves on)"""
    keys = db.scalars(
        select(models.Alert.dedupe_key).where(
            models.Alert.packet_id == t.packet_id,
            models.Alert.dedupe_key.like(f"stopped:{t.id}:%"),
        )
    ).all()
    for key in keys:
        prev = db.get(models.TripPing, uuid.UUID(str(key).rsplit(":", 1)[1]))
        if prev is None:
            continue
        later = [p for p in pings(db, t.id) if clock.to_utc(p.at) >= clock.to_utc(prev.at)]
        if all(
            geo.haversine_m(p.lat, p.lng, prev.lat, prev.lng) <= 2 * STOP_RADIUS_M for p in later
        ):
            return True
    return False


def evaluate_trips(
    db: Session,
    raise_once: Any,
    out: list[models.Alert],
    packet_ids: list[str] | None,
    now: datetime,
) -> None:
    from app.seals.alerts import ist

    q = select(models.Trip).where(models.Trip.status == "active")
    if packet_ids is not None:
        q = q.where(models.Trip.packet_id.in_(packet_ids))
    for t in db.scalars(q):
        s = state(db, t, now)
        driver = db.get(models.User, t.driver_id)
        who = driver.code if driver else "?"
        _, b = ends(db, t)
        if s["stopped_since"] is not None and not _same_stop(db, t, s["stopped_since"]):
            p = s["stopped_since"]
            raise_once(
                db,
                out,
                f"stopped:{t.id}:{p.id}",
                "vehicle_stopped",
                "amber",
                f"{who}'s van with {t.packet_id} has not moved since {ist(p.at)} "
                f"(over {STOP_MINUTES} min, not at '{b.name}'). Call the driver.",
                t.packet_id,
            )
        if s["off_route_at"] is not None:
            p = s["off_route_at"]
            raise_once(
                db,
                out,
                f"offroute:{t.id}",
                "off_route",
                "red",
                f"{who}'s van with {t.packet_id} was {s['off_route_m'] / 1000:.1f} km off its "
                f"route at {ist(p.at)} (allowed {OFF_ROUTE_M / 1000:.1f} km).",
                t.packet_id,
            )
        if s["silent_min"] is not None and s["silent_min"] >= LOST_MINUTES:
            last = s["pings"][-1]
            raise_once(
                db,
                out,
                f"lost:{t.id}:{last.id}",
                "tracking_lost",
                "amber",
                f"No location from {who}'s van with {t.packet_id} since {ist(last.at)} "
                f"({s['silent_min']:.0f} min). Phone off or out of signal: call the driver.",
                t.packet_id,
            )


def path(
    a: tuple[float, float], b: tuple[float, float], n: int, rng: random.Random, bend_m: float = 500
) -> list[tuple[float, float]]:
    """A plausible road-ish path: a gentle curve from a to b with a little GPS jitter."""
    k = 111_320.0
    c = math.cos(math.radians(a[0]))
    dx, dy = (b[1] - a[1]) * k * c, (b[0] - a[0]) * k
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L  # unit normal
    bend = rng.uniform(-bend_m, bend_m)
    pts = []
    for i in range(n + 1):
        u = i / n
        off = bend * 4 * u * (1 - u)
        x = a[1] * k * c + u * dx + off * nx + rng.uniform(-15, 15)
        y = a[0] * k + u * dy + off * ny + rng.uniform(-15, 15)
        pts.append((y / k, x / (k * c)))
    return pts


def seed_trails(db: Session, seed: int = 42) -> int:
    """Finished trips get the trail their van drove (a fix a minute). Open trips get none:
    the drivers' phones are not reporting yet (scripts/drive.py or the scanner's trip mode
    start that)."""
    rng = random.Random(seed)
    n = 0
    for t in db.scalars(
        select(models.Trip).where(models.Trip.status == "ended").order_by(models.Trip.packet_id)
    ):
        if t.ended_at is None or pings(db, t.id):
            continue
        a, b = ends(db, t)
        start, end = clock.to_utc(t.started_at), clock.to_utc(t.ended_at)
        minutes = max(int((end - start).total_seconds() // 60), 2)
        for i, (lat, lng) in enumerate(path((a.lat, a.lng), (b.lat, b.lng), minutes, rng)):
            db.add(
                models.TripPing(
                    trip_id=t.id,
                    at=start + (end - start) * (i / minutes),
                    lat=lat,
                    lng=lng,
                    accuracy_m=rng.uniform(5, 25),
                    server_time=start + (end - start) * (i / minutes),
                )
            )
            n += 1
        db.flush()
        ledger.append(
            db, t.driver_id, "seals.track", "packet", t.packet_id,
            {"trip": str(t.id), "points": minutes + 1, "seed": True},
        )  # fmt: skip
    return n
