"""Handoff receipts.

A block of questions moves setter -> translator -> approver. At each step the sender
records a SHA-256 over the block's sealed content (ciphertexts only; nobody reads text
to hand it on) and the receiver confirms it. If the content changed after it was sent,
the receipt is refused and the handoff goes back to the sender. Both sides write a
ledger event (handoff.send, handoff.receive or handoff.return). Only blocks an approver
has received enter the Risk Compiler's pool.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.config import settings
from app.core.security import sha256_hex
from app.db import models
from app.handoff import schemas as hs

NEXT = {"to_translator": "to_approver"}


class HandoffError(Exception):
    pass


def _holders(db: Session, stage: str) -> dict[str, models.User]:
    """block_id -> the user assigned to that stage of the block."""
    out: dict[str, models.User] = {}
    for a, u in db.execute(
        select(models.Assignment, models.User)
        .join(models.User, models.User.id == models.Assignment.user_id)
        .where(models.Assignment.stage == stage)
    ):
        out[a.block_id] = u
    return out


def blocks(db: Session) -> list[str]:
    return sorted(
        {b for b in db.scalars(select(models.Question.block_id).distinct()) if b is not None}
    )


def content_hash(db: Session, block_id: str, stage: str) -> tuple[str, int]:
    """SHA-256 over the block's sealed questions and versions (plus Hindi versions once
    they go to an approver). Ciphertexts only: computing it reveals no text."""
    qs = list(
        db.scalars(
            select(models.Question)
            .where(models.Question.block_id == block_id, models.Question.is_decoy.is_(False))
            .order_by(models.Question.code)
        )
    )
    ids = [q.id for q in qs]
    lines = [f"{q.code}:q:{sha256_hex(q.ciphertext)}" for q in qs]
    code = {q.id: q.code for q in qs}
    for v in db.scalars(
        select(models.Variant)
        .where(models.Variant.question_id.in_(ids))
        .order_by(models.Variant.question_id, models.Variant.variant_index)
    ):
        lines.append(f"{code[v.question_id]}:v{v.variant_index}:{sha256_hex(v.ciphertext)}")
    if stage == "to_approver":
        for t in db.scalars(
            select(models.Translation)
            .where(models.Translation.question_id.in_(ids))
            .order_by(models.Translation.question_id, models.Translation.variant_index)
        ):
            lines.append(
                f"{code[t.question_id]}:{t.lang}{t.variant_index}:{sha256_hex(t.ciphertext)}"
            )
    lines.sort()
    return sha256_hex("\n".join(lines).encode()), len(qs)


def ready_blocks(db: Session) -> set[str]:
    return set(
        db.scalars(
            select(models.Handoff.block_id).where(
                models.Handoff.stage == "to_approver", models.Handoff.status == "received"
            )
        )
    )


def _open(db: Session, block_id: str, stage: str) -> models.Handoff | None:
    return db.scalar(
        select(models.Handoff).where(
            models.Handoff.block_id == block_id,
            models.Handoff.stage == stage,
            models.Handoff.status.in_(("sent", "received")),
        )
    )


def _user(db: Session, code: str) -> models.User:
    u = db.scalar(select(models.User).where(models.User.code == code))
    if u is None:
        raise LookupError(f"No user {code}")
    return u


def _stage_for(db: Session, actor: models.User, block_id: str) -> str:
    if _holders(db, "set").get(block_id) == actor:
        return "to_translator"
    if _holders(db, "translate").get(block_id) == actor:
        return "to_approver"
    raise HandoffError(f"{actor.code} holds neither the setting nor the translation of {block_id}.")


def send(
    db: Session, actor: models.User, block_id: str, to_code: str | None = None
) -> models.Handoff:
    if block_id not in blocks(db):
        raise LookupError(f"No block {block_id}")
    stage = _stage_for(db, actor, block_id)
    if _open(db, block_id, stage) is not None:
        raise HandoffError(f"{block_id} has already been handed on at this step.")
    if stage == "to_translator":
        expected = _holders(db, "translate").get(block_id)
        if expected is None:
            raise HandoffError(f"{block_id} has no translator assigned.")
        to = _user(db, to_code) if to_code else expected
        if to != expected:
            raise HandoffError(f"{block_id} goes to its translator, {expected.code}.")
    else:
        prev = _open(db, block_id, "to_translator")
        if prev is None or prev.status != "received":
            raise HandoffError(f"{block_id} has not been received from its setter yet.")
        approvers = sorted(settings.paper_approvers)
        to = _user(db, to_code or approvers[0])
        if to.code not in settings.paper_approvers:
            raise HandoffError(f"Blocks go to a paper approver ({', '.join(approvers)}).")
    digest, n = content_hash(db, block_id, stage)
    now = clock.now()
    h = models.Handoff(
        block_id=block_id,
        stage=stage,
        from_user_id=actor.id,
        to_user_id=to.id,
        content_hash=digest,
        items=n,
        status="sent",
        sent_at=now,
        sent_seq=0,
    )
    db.add(h)
    db.flush()
    ev = ledger.append(
        db,
        actor.id,
        "handoff.send",
        "handoff",
        str(h.id),
        {"block": block_id, "stage": stage, "to": str(to.id), "items": n, "hash": digest},
    )
    h.sent_seq = ev.seq
    return h


def receive(db: Session, actor: models.User, handoff_id: uuid.UUID) -> tuple[models.Handoff, bool]:
    h = db.get(models.Handoff, handoff_id)
    if h is None:
        raise LookupError("No such handoff")
    if h.to_user_id != actor.id:
        raise HandoffError("Only the person it was sent to can confirm a handoff.")
    if h.status != "sent":
        raise HandoffError(f"This handoff is already {h.status}.")
    digest, n = content_hash(db, h.block_id, h.stage)
    now = clock.now()
    if digest != h.content_hash:
        h.status = "returned"
        ledger.append(
            db,
            actor.id,
            "handoff.return",
            "handoff",
            str(h.id),
            {"block": h.block_id, "sent_hash": h.content_hash, "found_hash": digest},
        )
        return h, False
    h.status = "received"
    h.received_at = now
    ev = ledger.append(
        db,
        actor.id,
        "handoff.receive",
        "handoff",
        str(h.id),
        {"block": h.block_id, "stage": h.stage, "items": n, "hash": digest},
    )
    h.received_seq = ev.seq
    return h, True


def row(h: models.Handoff, users: dict[uuid.UUID, models.User]) -> hs.HandoffRow:
    return hs.HandoffRow(
        id=str(h.id),
        block_id=h.block_id,
        stage=h.stage,  # type: ignore[arg-type]
        stage_label=hs.STAGE_LABELS[h.stage],
        from_code=users[h.from_user_id].code,
        to_code=users[h.to_user_id].code,
        items=h.items,
        content_hash=h.content_hash,
        status=h.status,  # type: ignore[arg-type]
        status_label=hs.STATUS_LABELS[h.status],
        sent_at=h.sent_at,
        sent_seq=h.sent_seq,
        received_at=h.received_at,
        received_seq=h.received_seq,
    )


def can_send(db: Session, actor: models.User) -> list[hs.CanSend]:
    out = []
    setters, translators = _holders(db, "set"), _holders(db, "translate")
    approvers = sorted(settings.paper_approvers)
    for b in blocks(db):
        if setters.get(b) == actor and _open(db, b, "to_translator") is None and b in translators:
            out.append(hs.CanSend(block_id=b, stage="to_translator", to_code=translators[b].code))
        if translators.get(b) == actor and approvers and _open(db, b, "to_approver") is None:
            prev = _open(db, b, "to_translator")
            if prev is not None and prev.status == "received":
                out.append(hs.CanSend(block_id=b, stage="to_approver", to_code=approvers[0]))
    return out


def listing(db: Session, actor: models.User) -> hs.HandoffsOut:
    users = {u.id: u for u in db.scalars(select(models.User))}
    q = select(models.Handoff).order_by(models.Handoff.block_id, models.Handoff.sent_at)
    if actor.role not in ("admin", "investigator"):
        q = q.where(
            (models.Handoff.from_user_id == actor.id) | (models.Handoff.to_user_id == actor.id)
        )
    counts: dict[str, dict[str, int]] = {"received": {}, "sent": {}}
    for h in db.scalars(select(models.Handoff)):
        if h.status in counts:
            counts[h.status][h.stage] = counts[h.status].get(h.stage, 0) + 1
    return hs.HandoffsOut(
        received=counts["received"],
        awaiting=counts["sent"],
        rows=[row(h, users) for h in db.scalars(q)],
        can_send=can_send(db, actor),
        blocks_total=len(blocks(db)),
        blocks_ready=sorted(ready_blocks(db)),
        approvers=sorted(settings.paper_approvers),
    )


PENDING_BLOCK = "PHY-B20"  # seeded: sent to the second approver, not yet received


def seed_handoffs(db: Session) -> dict[str, int]:
    """Every block handed setter -> translator -> approver, except one left waiting for
    the second approver's receipt (so the demo can show a block entering the pool)."""
    if db.scalar(select(models.Handoff.id).limit(1)) is not None:
        return {"handoffs": 0}
    setters, translators = _holders(db, "set"), _holders(db, "translate")
    approvers = sorted(settings.paper_approvers)
    if not approvers:
        return {"handoffs": 0}
    n = 0
    for i, b in enumerate(blocks(db)):
        if b not in setters or b not in translators:
            continue
        h1 = send(db, setters[b], b)
        receive(db, translators[b], h1.id)
        to = approvers[i % len(approvers)] if b != PENDING_BLOCK else approvers[-1]
        h2 = send(db, translators[b], b, to)
        if b != PENDING_BLOCK:
            receive(db, _user(db, to), h2.id)
        n += 2
    return {"handoffs": n}
