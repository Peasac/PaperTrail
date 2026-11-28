"""Press packing station.

At the press every booklet's QR is scanned into its envelope. A booklet planned for a
different envelope, one already packed, or a QR that fails its signature is refused on
the spot. The envelope can be sealed only when every planned booklet is in. Each scan
and the seal write a ledger event (seals.pack, seals.seal). An envelope that leaves the
press unsealed raises an `unpacked_dispatch` alert (seals/alerts.py).
"""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.security import sign_qr, verify_qr
from app.db import models

RESULT_LABELS = {
    "packed": "Packed",
    "wrong_envelope": "Refused: belongs to another envelope",
    "duplicate": "Refused: already packed",
    "bad_qr": "Refused: QR signature fails",
    "not_planned": "Refused: not a booklet of this paper",
}


class PackingError(Exception):
    pass


def _envelope(db: Session, envelope_id: str) -> models.Packet:
    e = db.get(models.Packet, envelope_id)
    if e is None or e.type != "envelope":
        raise LookupError(f"No envelope {envelope_id}")
    return e


def planned(db: Session, envelope_id: str) -> list[int]:
    """Booklets planned for the envelope (its current paper)."""
    e = _envelope(db, envelope_id)
    q = select(models.Booklet.id).where(models.Booklet.envelope_id == envelope_id)
    if e.paper_id is not None:
        q = q.where(models.Booklet.paper_id == e.paper_id)
    return sorted(db.scalars(q))


def packed_ids(db: Session, envelope_id: str) -> set[int]:
    return {
        b
        for b in db.scalars(
            select(models.PackScan.booklet_id).where(
                models.PackScan.envelope_id == envelope_id, models.PackScan.result == "packed"
            )
        )
        if b is not None
    }


def pack(
    db: Session, actor: models.User | None, envelope_id: str, qr_payload: str
) -> tuple[models.PackScan, str]:
    """Scan one booklet QR into an envelope. Refusals are recorded too."""
    e = _envelope(db, envelope_id)
    if e.packed_at is not None:
        raise PackingError(f"{envelope_id} is already sealed.")
    raw = verify_qr(qr_payload)
    bid = int(raw) if raw is not None and raw.isdigit() else None
    booklet = db.get(models.Booklet, bid) if bid is not None else None
    message: str
    if raw is None:
        result, message = "bad_qr", "This QR fails its signature check: forged or retyped."
    elif booklet is None:
        result, message = "not_planned", f"{raw} is not a booklet of any printed paper."
    elif booklet.envelope_id != envelope_id or booklet.paper_id != e.paper_id:
        result = "wrong_envelope"
        message = f"Booklet {bid} belongs in {booklet.envelope_id}, not {envelope_id}."
    elif bid in packed_ids(db, envelope_id):
        result, message = "duplicate", f"Booklet {bid} is already in {envelope_id}."
    else:
        result = "packed"
        n = len(packed_ids(db, envelope_id)) + 1
        message = f"Booklet {bid} packed ({n} of {len(planned(db, envelope_id))})."
    row = models.PackScan(
        envelope_id=envelope_id,
        booklet_id=bid,
        user_id=actor.id if actor else None,
        at=clock.now(),
        result=result,
    )
    db.add(row)
    db.flush()
    ledger.append(
        db,
        actor.id if actor else None,
        "seals.pack",
        "packet",
        envelope_id,
        {"booklet": bid, "result": result, "scan": str(row.id)},
    )
    return row, message


def seal(db: Session, actor: models.User | None, envelope_id: str) -> models.Packet:
    e = _envelope(db, envelope_id)
    if e.packed_at is not None:
        raise PackingError(f"{envelope_id} is already sealed.")
    want = planned(db, envelope_id)
    have = packed_ids(db, envelope_id)
    missing = [b for b in want if b not in have]
    if not want:
        raise PackingError(f"{envelope_id} has no booklets planned.")
    if missing:
        raise PackingError(
            f"{envelope_id} is missing {len(missing)} of {len(want)} booklets; it cannot be "
            "sealed until every planned booklet is scanned in."
        )
    e.packed_at = clock.now()
    e.packed_by = actor.id if actor else None
    ledger.append(
        db,
        actor.id if actor else None,
        "seals.seal",
        "packet",
        envelope_id,
        {"booklets": len(want)},
    )
    return e


def station(db: Session, envelope_id: str) -> dict[str, Any]:
    e = _envelope(db, envelope_id)
    want = planned(db, envelope_id)
    have = packed_ids(db, envelope_id)
    recent = list(
        db.scalars(
            select(models.PackScan)
            .where(models.PackScan.envelope_id == envelope_id)
            .order_by(models.PackScan.at.desc())
            .limit(12)
        )
    )
    return {
        "envelope_id": e.id,
        "status": e.status,
        "planned": len(want),
        "packed": len([b for b in want if b in have]),
        "sealed": e.packed_at is not None,
        "packed_at": e.packed_at,
        "missing": [b for b in want if b not in have][:60],
        "recent": recent,
    }


def envelopes(db: Session) -> list[dict[str, Any]]:
    """Every envelope with booklets, unsealed first."""
    counts: dict[str, int] = dict(
        db.execute(
            select(models.Booklet.envelope_id, func.count(models.Booklet.id))
            .join(models.Packet, models.Packet.id == models.Booklet.envelope_id)
            .where(models.Booklet.paper_id == models.Packet.paper_id)
            .group_by(models.Booklet.envelope_id)
        )
        .tuples()
        .all()
    )
    packed: dict[str, int] = dict(
        db.execute(
            select(models.PackScan.envelope_id, func.count(models.PackScan.id))
            .where(models.PackScan.result == "packed")
            .group_by(models.PackScan.envelope_id)
        )
        .tuples()
        .all()
    )
    rows = []
    for e in db.scalars(
        select(models.Packet).where(models.Packet.type == "envelope").order_by(models.Packet.id)
    ):
        if e.id not in counts:
            continue
        rows.append(
            {
                "envelope_id": e.id,
                "status": e.status,
                "planned": counts[e.id],
                "packed": packed.get(e.id, 0),
                "sealed": e.packed_at is not None,
            }
        )
    rows.sort(key=lambda r: (r["sealed"], r["envelope_id"]))
    return rows


def seed_packed(db: Session) -> int:
    """Envelopes that already left the press were packed and sealed there, an hour before
    their first scan. One summarising ledger event per envelope."""
    n = 0
    for e in db.scalars(
        select(models.Packet).where(
            models.Packet.type == "envelope", models.Packet.packed_at.is_(None)
        )
    ):
        want = planned(db, e.id)
        if not want or e.status == "at_press":
            continue
        first = db.scalar(
            select(func.min(models.Scan.scanned_at)).where(models.Scan.packet_id == e.id)
        )
        at = (first or clock.now()) - timedelta(hours=1)
        for b in want:
            db.add(models.PackScan(envelope_id=e.id, booklet_id=b, at=at, result="packed"))
        e.packed_at = at
        db.flush()
        ledger.append(db, None, "seals.seal", "packet", e.id, {"booklets": len(want), "seed": True})
        n += 1
    return n


RESERVE_PREFIX = "E-R"


def print_reserve(db: Session, actor: models.User | None, seed: int = 7) -> models.Packet:
    """Print a reserve envelope at the press: a spare packet of booklets for the story
    centre, held at the press. It starts unpacked, so the packing station can show a full
    pack and seal."""
    paper = db.scalar(select(models.Paper).where(models.Paper.status == "signed"))
    if paper is None:
        raise PackingError("No signed paper to print.")
    from app.dna.booklets import PER_ENVELOPE, SETS, STORY_ENVELOPE

    story = db.get(models.Packet, STORY_ENVELOPE)
    template = story or db.scalar(select(models.Packet).where(models.Packet.type == "envelope"))
    if template is None:
        raise PackingError("No physical chain yet.")
    k = (
        db.scalar(
            select(func.count(models.Packet.id)).where(models.Packet.id.like(f"{RESERVE_PREFIX}%"))
        )
        or 0
    ) + 1
    pid = f"{RESERVE_PREFIX}{k:02d}"
    e = models.Packet(
        id=pid,
        type="envelope",
        parent_id=None,
        paper_id=paper.id,
        centre_site_id=template.centre_site_id,
        qr_payload=sign_qr(pid),
        status="at_press",
    )
    db.add(e)
    db.flush()
    rng = random.Random(seed * 1000 + k)
    taken = set(db.scalars(select(models.Booklet.id)))
    pool = [i for i in range(10000, 99999) if i not in taken]
    ids = rng.sample(pool, PER_ENVELOPE)
    for seat, bid in enumerate(ids):
        db.add(
            models.Booklet(
                id=bid,
                paper_id=paper.id,
                set_code=SETS[seat % len(SETS)],
                centre_site_id=e.centre_site_id,
                room="Reserve",
                envelope_id=pid,
                printed_at=clock.now(),
                qr_payload=sign_qr(str(bid)),
            )
        )
    db.flush()
    ledger.append(
        db,
        actor.id if actor else None,
        "seals.reserve",
        "packet",
        pid,
        {"paper": str(paper.id), "booklets": PER_ENVELOPE},
    )
    return e


def demo_payload(db: Session, envelope_id: str, kind: str) -> str:
    """A QR for the demo buttons (DEMO_MODE only): the next booklet, one from another
    envelope, one already packed, or a forged one."""
    want = planned(db, envelope_id)
    have = packed_ids(db, envelope_id)
    if kind == "next":
        nxt = next((b for b in want if b not in have), None)
        if nxt is None:
            raise PackingError("Every planned booklet is already packed.")
        return sign_qr(str(nxt))
    if kind == "again":
        if not have:
            raise PackingError("Pack a booklet first.")
        return sign_qr(str(min(have)))
    if kind == "other":
        other = db.scalar(
            select(models.Booklet.id)
            .where(models.Booklet.envelope_id != envelope_id)
            .order_by(models.Booklet.id)
            .limit(1)
        )
        if other is None:
            raise PackingError("No other envelope has booklets.")
        return sign_qr(str(other))
    if kind == "forged":
        nxt = next((b for b in want if b not in have), want[0] if want else 1000)
        good = sign_qr(str(nxt))
        return good[:-2] + ("AA" if not good.endswith("AA") else "BB")
    raise ValueError(kind)
