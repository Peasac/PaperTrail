"""Driver tracking between scans: trips open on a driver's scan-out, close at the next
scan; stopped, off-route and silent vans raise alerts."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.db import models
from app.main import create_app
from app.seals import tracking
from app.seals.generator import seed_chain
from tests.conftest import login


@pytest.fixture
def chain(seeded: Session) -> Session:
    seed_chain(seeded)
    seeded.commit()
    return seeded


@pytest.fixture
def api(chain: Session) -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def _trip(db: Session, packet: str) -> models.Trip:
    t = tracking.active_trip(db, packet)
    assert t is not None
    return t


def _fixes(points: list[tuple[float, float]], start, step_min: float = 1) -> list[dict]:
    return [
        {
            "lat": la,
            "lng": ln,
            "accuracy_m": 12,
            "at": (start + timedelta(minutes=i * step_min)).isoformat(),
        }
        for i, (la, ln) in enumerate(points)
    ]


def test_trips_follow_scans_and_seeded_trails(chain: Session) -> None:
    ended = list(chain.scalars(select(models.Trip).where(models.Trip.status == "ended")))
    active = list(chain.scalars(select(models.Trip).where(models.Trip.status == "active")))
    # containers that reached their centre drove a finished trip with a trail
    assert ended and all(len(tracking.pings(chain, t.id)) > 5 for t in ended)
    # the two still on the road have an open trip, not yet reporting
    assert sorted(t.packet_id for t in active) == ["C-04", "C-06"]
    assert all(tracking.state(chain, t)["state"] == "not_tracked" for t in active)
    from app.seals.alerts import evaluate

    kinds = {a.kind for a in evaluate(chain)}
    assert not kinds & {"vehicle_stopped", "off_route", "tracking_lost"}


def test_moving_then_stopped_raises_amber(api: TestClient, chain: Session) -> None:
    t = _trip(chain, "C-06")
    a, b = tracking.ends(chain, t)
    now = clock.to_utc(clock.now())
    import random

    road = tracking.path((a.lat, a.lng), (b.lat, b.lng), 20, random.Random(1))
    h = login(api, "controller", "CT-02")
    # 8 minutes of driving, then 18 minutes parked half way
    moving = road[:9]
    parked = [road[8]] * 18
    r = api.post(
        "/api/trips/pings",
        headers=h,
        json={"fixes": _fixes(moving + parked, now - timedelta(minutes=26))},
    )
    assert r.status_code == 200
    assert sorted(r.json()["trips"]) == ["C-04", "C-06"]
    kinds = {a["kind"]: a for a in r.json()["alerts_raised"]}
    assert "vehicle_stopped" in kinds and kinds["vehicle_stopped"]["severity"] == "amber"
    trips = {x["packet_id"]: x for x in api.get("/api/trips?active_only=true", headers=h).json()}
    assert trips["C-06"]["state"] == "stopped" and trips["C-06"]["points"] == 27
    # driving on clears the state (the alert stays in the record)
    r = api.post("/api/trips/pings", headers=h, json={"fixes": _fixes(road[9:12], now)})
    trips = {x["packet_id"]: x for x in api.get("/api/trips?active_only=true", headers=h).json()}
    assert trips["C-06"]["state"] == "moving"


def test_off_route_and_silent(api: TestClient, chain: Session) -> None:
    t = _trip(chain, "C-04")
    a, _ = tracking.ends(chain, t)
    now = clock.to_utc(clock.now())
    h = login(api, "controller", "CT-02")
    far = (a.lat + 0.05, a.lng - 0.05)  # about 7 km away
    r = api.post(
        "/api/trips/pings",
        headers=h,
        json={"fixes": _fixes([(a.lat, a.lng), far], now - timedelta(minutes=14), 2)},
    )
    kinds = {x["kind"] for x in r.json()["alerts_raised"]}
    assert "off_route" in kinds
    # last fix 12 minutes ago: silent
    assert "tracking_lost" in kinds
    # the ledger has one seals.track per trip for that batch, with the points' hash
    ev = chain.scalars(
        select(models.LedgerEvent).where(models.LedgerEvent.type == "seals.track")
    ).all()
    assert any(e.payload.get("points") == 2 and len(e.payload.get("hash", "")) == 64 for e in ev)


def test_arrival_scan_ends_the_trip(chain: Session) -> None:
    from app.seals.service import record_scan

    t = _trip(chain, "C-04")
    _, b = tracking.ends(chain, t)
    c = chain.get(models.Packet, "C-04")
    driver = chain.scalar(select(models.User).where(models.User.code == "CT-02"))
    assert c is not None and driver is not None
    record_scan(
        chain,
        user=driver,
        qr_payload=c.qr_payload,
        lat=b.lat,
        lng=b.lng,
        accuracy_m=10,
        device_time=clock.now(),
        device_id="test",
    )
    chain.refresh(t)
    assert t.status == "ended" and t.ended_at is not None
    types = [
        e.type
        for e in chain.scalars(
            select(models.LedgerEvent)
            .where(models.LedgerEvent.object_id == "C-04")
            .order_by(models.LedgerEvent.seq)
        )
    ]
    assert types[-2:] == ["seals.trip_end", "seals.scan"]
