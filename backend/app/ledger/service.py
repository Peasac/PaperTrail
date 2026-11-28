"""Witness Ledger service: verify, checkpoints, witness sync, tamper demo."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import clock, schemas
from app.core.config import settings
from app.core.security import public_key_b64, sign_bytes, verify_signature
from app.db import models
from app.ledger import chain
from app.ledger.merkle import merkle_root

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- read


def _codes(db: Session, actor_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not actor_ids:
        return {}
    rows = db.execute(
        select(models.User.id, models.User.code).where(models.User.id.in_(actor_ids))
    ).all()
    return {r.id: r.code for r in rows}


def to_schema(rows: list[models.LedgerEvent], db: Session) -> list[schemas.LedgerEvent]:
    codes = _codes(db, {r.actor_id for r in rows if r.actor_id})
    return [
        schemas.LedgerEvent(
            seq=r.seq,
            at=clock.iso(r.at),
            actor_code=codes.get(r.actor_id) if r.actor_id else None,
            type=r.type,
            object_type=r.object_type,
            object_id=r.object_id,
            payload=r.payload,
            prev_hash=r.prev_hash,
            hash=r.hash,
            signature=r.signature,
        )
        for r in rows
    ]


def list_events(
    db: Session,
    from_seq: int | None = None,
    to_seq: int | None = None,
    type: str | None = None,
    object_id: str | None = None,
    limit: int = 100,
    order: str = "asc",
) -> tuple[list[models.LedgerEvent], int | None]:
    """One page of events. `order="desc"` returns the newest first (next_seq then
    points further back in time)."""
    desc = order == "desc"
    q = select(models.LedgerEvent).order_by(
        models.LedgerEvent.seq.desc() if desc else models.LedgerEvent.seq
    )
    if from_seq is not None:
        q = q.where(models.LedgerEvent.seq >= from_seq)
    if to_seq is not None:
        q = q.where(models.LedgerEvent.seq <= to_seq)
    # in desc order, paging continues with to_seq=next_seq
    if type:
        q = q.where(models.LedgerEvent.type == type)
    if object_id:
        q = q.where(models.LedgerEvent.object_id == object_id)
    rows = list(db.scalars(q.limit(limit + 1)))
    next_seq = rows[limit].seq if len(rows) > limit else None
    return rows[:limit], next_seq


def events_for(db: Session, object_ids: list[str]) -> list[models.LedgerEvent]:
    """All events about any of these objects, oldest first (for the evidence pack)."""
    if not object_ids:
        return []
    q = (
        select(models.LedgerEvent)
        .where(models.LedgerEvent.object_id.in_([str(o) for o in object_ids]))
        .order_by(models.LedgerEvent.seq)
    )
    return list(db.scalars(q))


# --------------------------------------------------------------------------- checkpoints


def _checkpoint_message(from_seq: int, to_seq: int, root: str) -> bytes:
    return chain.canonical_json({"from_seq": from_seq, "to_seq": to_seq, "merkle_root": root})


def checkpoint_schema(cp: models.Checkpoint) -> schemas.Checkpoint:
    return schemas.Checkpoint(
        id=str(cp.id),
        from_seq=cp.from_seq,
        to_seq=cp.to_seq,
        merkle_root=cp.merkle_root,
        signature=cp.signature,
        sent_to_witness_at=cp.sent_to_witness_at,
        witness_ack=cp.witness_ack,
    )


def list_checkpoints(db: Session) -> list[models.Checkpoint]:
    q = select(models.Checkpoint).order_by(models.Checkpoint.to_seq)
    return list(db.scalars(q.execution_options(populate_existing=True)))


def create_checkpoint(db: Session, actor_id: uuid.UUID | None = None) -> models.Checkpoint | None:
    """Checkpoint every event since the last checkpoint. Returns None if nothing is new."""
    last = db.scalar(select(models.Checkpoint).order_by(models.Checkpoint.to_seq.desc()).limit(1))
    from_seq = (last.to_seq + 1) if last else 1
    to_seq = chain.max_seq(db)
    if to_seq < from_seq:
        return None
    hashes = list(
        db.scalars(
            select(models.LedgerEvent.hash)
            .where(models.LedgerEvent.seq.between(from_seq, to_seq))
            .order_by(models.LedgerEvent.seq)
        )
    )
    root = merkle_root(hashes)
    cp = models.Checkpoint(
        from_seq=from_seq,
        to_seq=to_seq,
        merkle_root=root,
        signature=sign_bytes(_checkpoint_message(from_seq, to_seq, root)),
    )
    db.add(cp)
    db.flush()
    chain.append(
        db,
        actor_id,
        "ledger.checkpoint",
        "checkpoint",
        str(cp.id),
        {"from_seq": from_seq, "to_seq": to_seq, "merkle_root": root},
    )
    send_to_witness(db, cp)
    return cp


def send_to_witness(db: Session, cp: models.Checkpoint) -> bool:
    """Post one checkpoint to the witness. Failure is logged and retried later."""
    body = {
        "from_seq": cp.from_seq,
        "to_seq": cp.to_seq,
        "merkle_root": cp.merkle_root,
        "signature": cp.signature,
        "public_key": public_key_b64(),
    }
    try:
        r = httpx.post(f"{settings.WITNESS_URL}/checkpoints", json=body, timeout=3)
        r.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("witness unreachable for checkpoint %s..%s: %s", cp.from_seq, cp.to_seq, exc)
        return False
    cp.sent_to_witness_at = clock.now()
    cp.witness_ack = str(r.json().get("id"))
    return True


def resend_pending(db: Session) -> int:
    pending = db.scalars(
        select(models.Checkpoint).where(models.Checkpoint.sent_to_witness_at.is_(None))
    )
    return sum(1 for cp in pending if send_to_witness(db, cp))


def fetch_witness_checkpoints() -> list[dict[str, Any]] | None:
    try:
        r = httpx.get(f"{settings.WITNESS_URL}/checkpoints", timeout=3)
        r.raise_for_status()
        data: list[dict[str, Any]] = r.json()
        return data
    except httpx.HTTPError:
        return None


def witness_ok() -> bool:
    try:
        return httpx.get(f"{settings.WITNESS_URL}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


# --------------------------------------------------------------------------- verify


def _check_checkpoints(db: Session, use_witness: bool) -> schemas.CheckpointCheck:
    cps = list_checkpoints(db)
    witness_rows = fetch_witness_checkpoints() if use_witness else None
    witness_by_to = {int(w["to_seq"]): w for w in witness_rows or []}

    def bad(cp_to: int, reason: str) -> schemas.CheckpointCheck:
        return schemas.CheckpointCheck(
            ok=False,
            total=len(cps),
            last=checkpoint_schema(cps[-1]) if cps else None,
            witness_reachable=witness_rows is not None if use_witness else None,
            first_bad_checkpoint_to_seq=cp_to,
            reason=reason,
        )

    for cp in cps:
        hashes = list(
            db.scalars(
                select(models.LedgerEvent.hash)
                .where(models.LedgerEvent.seq.between(cp.from_seq, cp.to_seq))
                .order_by(models.LedgerEvent.seq)
            )
        )
        if len(hashes) != cp.to_seq - cp.from_seq + 1:
            return bad(cp.to_seq, "events covered by this checkpoint are missing")
        if merkle_root(hashes) != cp.merkle_root:
            return bad(cp.to_seq, "Merkle root no longer matches the stored events")
        msg = _checkpoint_message(cp.from_seq, cp.to_seq, cp.merkle_root)
        if not verify_signature(msg, cp.signature):
            return bad(cp.to_seq, "checkpoint signature is invalid")
        if witness_rows is not None and cp.witness_ack:
            w = witness_by_to.get(cp.to_seq)
            if w is None:
                return bad(cp.to_seq, "witness has no copy of this checkpoint")
            if w["merkle_root"] != cp.merkle_root:
                return bad(cp.to_seq, "witness copy has a different Merkle root")

    if witness_rows is not None:
        local_to = {cp.to_seq for cp in cps}
        for to_seq in sorted(witness_by_to):
            if to_seq not in local_to:
                return bad(to_seq, "witness holds a checkpoint that is missing locally")

    return schemas.CheckpointCheck(
        ok=True,
        total=len(cps),
        last=checkpoint_schema(cps[-1]) if cps else None,
        witness_reachable=witness_rows is not None if use_witness else None,
    )


def verify(db: Session, use_witness: bool = True) -> schemas.VerifyResult:
    """Recompute the whole chain and compare it with the checkpoints (and the witness)."""
    # populate_existing: always read what is in the database, never a cached copy
    q = select(models.LedgerEvent).order_by(models.LedgerEvent.seq)
    rows = list(db.scalars(q.execution_options(populate_existing=True)))
    first_bad, reason = chain.check_chain(rows)
    cps = _check_checkpoints(db, use_witness)
    return schemas.VerifyResult(
        ok=first_bad is None and cps.ok,
        checked=len(rows),
        first_bad_seq=first_bad,
        reason=reason,
        checkpoints=cps,
    )


# --------------------------------------------------------------------------- tamper demo

TAMPER_FIELDS = ("payload", "actor_id", "at")


def tamper(db: Session, actor_id: uuid.UUID, seq: int, field: str, value: Any) -> None:
    """DEMO ONLY: edit one ledger row directly in SQL, bypassing the chain.

    The router guards this with DEMO_MODE. It is the only UPDATE against
    ledger_events anywhere in the code base. The tamper itself is then logged
    honestly as a new `demo.tamper` event.
    """
    if field not in TAMPER_FIELDS:
        raise ValueError(f"field must be one of {TAMPER_FIELDS}")
    row = db.get(models.LedgerEvent, seq)
    if row is None:
        raise LookupError(f"no ledger event with seq {seq}")
    params: dict[str, Any] = {"seq": seq}
    if field == "payload":
        new_payload = value if isinstance(value, dict) else {"edited": value}
        sql = "UPDATE ledger_events SET payload = :v WHERE seq = :seq"
        params["v"] = chain.canonical_json(new_payload).decode()
        if db.get_bind().dialect.name == "postgresql":
            sql = "UPDATE ledger_events SET payload = CAST(:v AS JSONB) WHERE seq = :seq"
    elif field == "actor_id":
        sql = "UPDATE ledger_events SET actor_id = :v WHERE seq = :seq"
        new_actor = uuid.UUID(str(value)) if value else uuid.uuid4()
        params["v"] = new_actor if db.get_bind().dialect.name == "postgresql" else new_actor.hex
    else:
        from datetime import datetime

        sql = "UPDATE ledger_events SET at = :v WHERE seq = :seq"
        new_at = clock.to_utc(datetime.fromisoformat(str(value).replace("Z", "+00:00")))
        if db.get_bind().dialect.name == "sqlite":  # SQLAlchemy's SQLite storage format
            params["v"] = new_at.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S.%f")
        else:
            params["v"] = new_at
    db.execute(text(sql), params)
    db.expire(row)
    chain.append(
        db, actor_id, "demo.tamper", "ledger_event", str(seq), {"seq": seq, "field": field}
    )
