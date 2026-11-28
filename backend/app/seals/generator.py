"""Physical chain: packets, route plans and the demo's pre-recorded scans. Owner: P1.

Shape (guide section 9): 1 press, 1 warehouse, 3 centres; 6 containers (2 per
centre) holding 5 envelopes each (30 envelopes). Envelope E-4471 sits in C-01
for centre C212 and is left un-opened for the live demo (Story B).

Routes are timed relative to the exam start T:

    seq  checkpoint          where       window               scanners
    1    Leave press         PRESS-1     T-11h .. T-10h       1
    2    Arrive warehouse    WH-1        T-10h .. T-9h        1
    3    Leave warehouse     WH-1        T-170m .. T-140m     1
    4    Arrive centre       centre      T-150m .. T-75m      1
    5    Open at centre      centre      T-30m .. T           2   (envelopes only)

A container scan covers its envelopes for seq 1-3; each envelope is scanned
again as it comes out at the centre (seq 4) and when it is opened (seq 5).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.security import sign_qr
from app.db import models

ENVELOPES_PER_CONTAINER = 5
CONTAINERS_PER_CENTRE = 2
FIRST_ENVELOPE = 4467  # so that E-4471 is the 5th envelope, in C-01 at centre C212
OPEN_REQUIRED_SCANNERS = 2


@dataclass(frozen=True)
class Leg:
    seq: int
    name: str
    site: str  # "press" | "warehouse" | "centre"
    start: timedelta  # relative to exam start
    end: timedelta
    kind: str = "handoff"
    scanners: int = 1
    radius_m: float = 150


ROUTE: tuple[Leg, ...] = (
    Leg(1, "Leave press", "press", timedelta(hours=-11), timedelta(hours=-10)),
    Leg(2, "Arrive warehouse", "warehouse", timedelta(hours=-10), timedelta(hours=-9)),
    Leg(3, "Leave warehouse", "warehouse", timedelta(minutes=-170), timedelta(minutes=-140)),
    Leg(
        4, "Arrive centre", "centre", timedelta(minutes=-150), timedelta(minutes=-75), radius_m=120
    ),
    Leg(
        5,
        "Open at centre",
        "centre",
        timedelta(minutes=-30),
        timedelta(0),
        kind="open",
        scanners=OPEN_REQUIRED_SCANNERS,
        radius_m=100,
    ),
)
COVERED_BY_CONTAINER = {1, 2, 3}


def _site(db: Session, kind: str) -> models.Site:
    site = db.scalar(select(models.Site).where(models.Site.kind == kind).order_by(models.Site.code))
    if site is None:
        raise LookupError(f"no {kind} site; run the cast seed first")
    return site


def _add_route(
    db: Session,
    packet: models.Packet,
    exam_start: datetime,
    press: models.Site,
    warehouse: models.Site,
    centre: models.Site,
) -> None:
    sites = {"press": press, "warehouse": warehouse, "centre": centre}
    for leg in ROUTE:
        if leg.kind == "open" and packet.type == "container":
            continue  # containers are not opened; their envelopes are
        s = sites[leg.site]
        db.add(
            models.RouteCheckpoint(
                packet_id=packet.id,
                seq=leg.seq,
                name=leg.name,
                site_id=s.id,
                lat=s.lat,
                lng=s.lng,
                radius_m=leg.radius_m,
                window_start=exam_start + leg.start,
                window_end=exam_start + leg.end,
                required_scanners=leg.scanners,
                kind=leg.kind,
            )
        )


def create_chain(
    db: Session,
    exam_start: datetime,
    paper_id: object | None = None,
    actor_id: object | None = None,
    envelopes_per_container: int = ENVELOPES_PER_CONTAINER,
) -> list[models.Packet]:
    """Create containers, envelopes and their route plans for every centre."""
    press, warehouse = _site(db, "press"), _site(db, "warehouse")
    centres = list(
        db.scalars(
            select(models.Site).where(models.Site.kind == "centre").order_by(models.Site.code)
        )
    )
    existing = db.scalar(select(models.Packet.id).limit(1))
    if existing is not None:
        raise ValueError("packets already exist; reset the database to regenerate")

    packets: list[models.Packet] = []
    c_no, e_no = 1, FIRST_ENVELOPE
    for centre in centres:
        for _ in range(CONTAINERS_PER_CENTRE):
            cid = f"C-{c_no:02d}"
            container = models.Packet(
                id=cid,
                type="container",
                paper_id=paper_id,
                centre_site_id=centre.id,
                qr_payload=sign_qr(cid),
                status="at_press",
            )
            db.add(container)
            packets.append(container)
            c_no += 1
            for _ in range(envelopes_per_container):
                eid = f"E-{e_no}"
                db.add(
                    env := models.Packet(
                        id=eid,
                        type="envelope",
                        parent_id=cid,
                        paper_id=paper_id,
                        centre_site_id=centre.id,
                        qr_payload=sign_qr(eid),
                        status="at_press",
                    )
                )
                packets.append(env)
                e_no += 1
    db.flush()
    for p in packets:
        site = db.get(models.Site, p.centre_site_id)
        assert site is not None
        _add_route(db, p, exam_start, press, warehouse, site)
        ledger.append(
            db,
            actor_id,  # type: ignore[arg-type]
            "seals.packet_create",
            "packet",
            p.id,
            {"type": p.type, "parent_id": p.parent_id, "centre": site.code},
        )
    db.flush()
    return packets


# --------------------------------------------------------------------------- demo history

# Which containers have already reached their centre when the demo starts.
ARRIVED_CONTAINERS = {"C-01", "C-02", "C-03", "C-05"}
# An envelope that arrived inside its container but was never scanned out (missed scan later).
NOT_SCANNED_OUT = {"E-4480"}
CENTRE_OFFICIAL = {"C212": "O-01", "C214": "O-03", "C219": "O-04"}


def _user(db: Session, code: str) -> models.User:
    u = db.scalar(select(models.User).where(models.User.code == code))
    if u is None:
        raise LookupError(f"user {code} missing; run the cast seed first")
    return u


def record_history(db: Session, exam_start: datetime, seed: int = 42) -> int:
    """Pre-recorded scans for the part of the journey that is already over.

    Every scan goes through the same path a phone scan does (`service.record_scan`
    with an explicit server time), so the ledger and statuses are consistent.
    """
    from app.seals.service import next_checkpoint, record_scan

    rng = random.Random(seed)
    now = clock.now()
    count = 0

    def jitter(lat: float, lng: float) -> tuple[float, float]:
        # within ~40 m of the checkpoint
        return lat + rng.uniform(-0.00035, 0.00035), lng + rng.uniform(-0.00035, 0.00035)

    def scan(packet: models.Packet, who: str, device: str, at: datetime) -> None:
        nonlocal count
        # stand where the next checkpoint is; record_scan matches the checkpoint itself
        target = next_checkpoint(db, packet, at)
        assert target is not None
        lat, lng = jitter(target.lat, target.lng)
        record_scan(
            db,
            user=_user(db, who),
            qr_payload=packet.qr_payload,
            lat=lat,
            lng=lng,
            accuracy_m=rng.uniform(6, 22),
            device_time=at,
            device_id=device,
            server_time=at,
            evaluate=False,
        )
        count += 1

    containers = list(
        db.scalars(
            select(models.Packet)
            .where(models.Packet.type == "container")
            .order_by(models.Packet.id)
        )
    )
    for c in containers:
        legs = {leg.seq: leg for leg in ROUTE}
        scan(
            c,
            "P-01",
            "press-desk-1",
            exam_start + legs[1].start + timedelta(minutes=rng.uniform(5, 40)),
        )
        scan(
            c,
            "CT-01",
            "van-ct01",
            exam_start + legs[2].start + timedelta(minutes=rng.uniform(10, 45)),
        )
        scan(
            c,
            "CT-02",
            "van-ct02",
            exam_start + legs[3].start + timedelta(minutes=rng.uniform(2, 20)),
        )
        if c.id in ARRIVED_CONTAINERS:
            arrive = exam_start + legs[4].start + timedelta(minutes=rng.uniform(5, 15))
            if arrive >= now:
                continue
            scan(c, "CT-02", "van-ct02", arrive)
            centre = db.get(models.Site, c.centre_site_id)
            assert centre is not None
            official = CENTRE_OFFICIAL[centre.code]
            envelopes = list(
                db.scalars(
                    select(models.Packet)
                    .where(models.Packet.parent_id == c.id)
                    .order_by(models.Packet.id)
                )
            )
            for i, e in enumerate(envelopes):
                if e.id in NOT_SCANNED_OUT:
                    continue
                t = arrive + timedelta(minutes=4 + i * 1.5 + rng.uniform(0, 1))
                if t < now:
                    scan(e, official, f"{centre.code.lower()}-tab-1", t)
    return count


def seed_chain(db: Session, seed: int = 42) -> dict[str, int]:
    """Create the demo's physical chain and its history. Idempotent: skips if packets exist."""
    if db.scalar(select(models.Packet.id).limit(1)) is not None:
        return {"packets": 0, "scans": 0}
    exam = db.scalar(select(models.Exam).order_by(models.Exam.starts_at).limit(1))
    if exam is None:
        raise LookupError("no exam; run the cast seed first")
    start = clock.to_utc(exam.starts_at)
    packets = create_chain(db, start)
    scans = record_history(db, start, seed)
    from app.seals.tracking import seed_trails

    pings = seed_trails(db, seed)
    return {"packets": len(packets), "scans": scans, "trail_points": pings}
