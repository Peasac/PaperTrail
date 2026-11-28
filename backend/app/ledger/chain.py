"""Witness Ledger: the hash chain (guide section 8.7).

    canonical_json = sorted keys, no spaces, UTF-8
    hash_n         = SHA256(bytes.fromhex(hash_{n-1}) || canonical_json(event_n))
    signature_n    = Ed25519(hash_n bytes), base64

The hashed event is {seq, at, actor_id, type, object_type, object_id, payload}.
The first event links to GENESIS (64 zeros).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import sign_bytes, verify_signature
from app.db import models

GENESIS = "0" * 64
_PG_LOCK_KEY = 0x50415045  # "PAPE": serialises appends on PostgreSQL


def canonical_json(obj: Any) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode("utf-8")


def event_body(
    seq: int,
    at: datetime,
    actor_id: uuid.UUID | None,
    type: str,
    object_type: str,
    object_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    return {
        "seq": seq,
        "at": clock.iso(at),
        "actor_id": str(actor_id) if actor_id else None,
        "type": type,
        "object_type": object_type,
        "object_id": object_id,
        "payload": payload,
    }


def compute_hash(prev_hash: str, body: dict[str, Any]) -> str:
    return hashlib.sha256(bytes.fromhex(prev_hash) + canonical_json(body)).hexdigest()


def row_body(row: models.LedgerEvent) -> dict[str, Any]:
    return event_body(
        row.seq, row.at, row.actor_id, row.type, row.object_type, row.object_id, row.payload
    )


def _normalise_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Round-trip through JSON so what we hash is exactly what the DB returns later."""
    result: dict[str, Any] = json.loads(canonical_json(payload))
    return result


def append(
    db: Session,
    actor_id: uuid.UUID | None,
    type: str,
    object_type: str,
    object_id: str,
    payload: dict[str, Any] | None = None,
) -> models.LedgerEvent:
    """Append one event inside the caller's transaction (do not commit here).

    `type` is `module.verb` from PLAN section 6. Payloads hold IDs and numbers,
    never question text or names.
    """
    if "." not in type:
        raise ValueError(f"Ledger event type must be 'module.verb', got {type!r}")
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _PG_LOCK_KEY})

    last = db.execute(
        select(models.LedgerEvent.seq, models.LedgerEvent.hash)
        .order_by(models.LedgerEvent.seq.desc())
        .limit(1)
    ).first()
    seq = (last.seq + 1) if last else 1
    prev_hash = last.hash if last else GENESIS

    at = clock.now()
    clean = _normalise_payload(payload or {})
    body = event_body(seq, at, actor_id, type, object_type, str(object_id), clean)
    digest = compute_hash(prev_hash, body)
    row = models.LedgerEvent(
        seq=seq,
        at=at,
        actor_id=actor_id,
        type=type,
        object_type=object_type,
        object_id=str(object_id),
        payload=clean,
        prev_hash=prev_hash,
        hash=digest,
        signature=sign_bytes(bytes.fromhex(digest)),
    )
    db.add(row)
    db.flush()
    return row


def check_chain(rows: list[models.LedgerEvent]) -> tuple[int | None, str | None]:
    """Return (first_bad_seq, reason) or (None, None) if every row checks out."""
    expected_prev = GENESIS
    expected_seq = 1
    for row in rows:
        if row.seq != expected_seq:
            return expected_seq, f"missing event: expected seq {expected_seq}, found {row.seq}"
        if row.prev_hash != expected_prev:
            return row.seq, "prev_hash does not match the previous event's hash"
        if compute_hash(row.prev_hash, row_body(row)) != row.hash:
            return row.seq, "contents changed: recomputed hash differs from stored hash"
        if not verify_signature(bytes.fromhex(row.hash), row.signature):
            return row.seq, "Ed25519 signature is invalid"
        expected_prev = row.hash
        expected_seq += 1
    return None, None


def max_seq(db: Session) -> int:
    return db.scalar(select(func.coalesce(func.max(models.LedgerEvent.seq), 0))) or 0
