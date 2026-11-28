"""Witness Ledger: the CLAUDE.md test "an edited row fails verify", and friends."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import ledger
from app.db import models
from app.ledger import chain, service


def _fill(db: Session, n: int = 5) -> None:
    actor = uuid.uuid4()
    for i in range(n):
        ledger.append(
            db, actor, "test.event", "thing", f"obj-{i}", {"i": i, "nested": {"b": 2, "a": 1}}
        )
    db.commit()


def test_chain_links_and_verifies(db: Session) -> None:
    _fill(db)
    rows = db.query(models.LedgerEvent).order_by(models.LedgerEvent.seq).all()
    assert [r.seq for r in rows] == [1, 2, 3, 4, 5]
    assert rows[0].prev_hash == chain.GENESIS
    assert all(rows[i].prev_hash == rows[i - 1].hash for i in range(1, 5))
    result = ledger.verify(db)
    assert result.ok and result.checked == 5 and result.first_bad_seq is None


def test_type_must_be_module_verb(db: Session) -> None:
    with pytest.raises(ValueError):
        ledger.append(db, None, "noverb", "x", "1", {})


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE ledger_events SET object_id = 'obj-999' WHERE seq = 3",
        "UPDATE ledger_events SET type = 'test.other' WHERE seq = 3",
    ],
)
def test_edited_row_fails_verify(db: Session, sql: str) -> None:
    _fill(db)
    db.execute(text(sql))
    db.commit()
    result = ledger.verify(db)
    assert not result.ok
    assert result.first_bad_seq == 3
    assert "contents changed" in (result.reason or "")


@pytest.mark.parametrize(
    "field,value", [("payload", {"i": 42}), ("actor_id", None), ("at", "2026-01-01T00:00:00Z")]
)
def test_tamper_helper_breaks_verify(db: Session, field: str, value: object) -> None:
    _fill(db)
    service.tamper(db, uuid.uuid4(), 2, field, value)
    db.commit()
    result = ledger.verify(db)
    assert not result.ok and result.first_bad_seq == 2
    # the tamper is itself logged honestly
    last = db.query(models.LedgerEvent).order_by(models.LedgerEvent.seq.desc()).first()
    assert last is not None and last.type == "demo.tamper"


def test_deleted_row_fails_verify(db: Session) -> None:
    _fill(db)
    db.execute(text("DELETE FROM ledger_events WHERE seq = 4"))
    db.commit()
    result = ledger.verify(db)
    assert not result.ok and result.first_bad_seq == 4 and "missing" in (result.reason or "")


def test_rewritten_hash_without_key_fails_signature(db: Session) -> None:
    """An attacker recomputes the hash after editing, but cannot sign without our key."""
    _fill(db)
    row = db.get(models.LedgerEvent, 5)
    assert row is not None
    body = chain.row_body(row) | {"payload": {"i": 99}}
    fake = chain.compute_hash(row.prev_hash, body)
    db.execute(
        text("UPDATE ledger_events SET payload = :p, hash = :h WHERE seq = 5"),
        {"p": '{"i":99}', "h": fake},
    )
    db.commit()
    result = ledger.verify(db)
    assert not result.ok and result.first_bad_seq == 5 and "signature" in (result.reason or "")


def test_checkpoint_covers_new_events_and_logs_itself(db: Session) -> None:
    _fill(db, 3)
    cp = service.create_checkpoint(db)
    db.commit()
    assert cp is not None and (cp.from_seq, cp.to_seq) == (1, 3)
    assert cp.sent_to_witness_at is None  # witness unreachable in this test
    cp2 = service.create_checkpoint(db)  # only the ledger.checkpoint event is new
    db.commit()
    assert cp2 is not None and (cp2.from_seq, cp2.to_seq) == (4, 4)
    assert ledger.verify(db).ok


def test_checkpoint_mismatch_is_detected(db: Session) -> None:
    """Someone rewrites a whole tail of the chain with a stolen key: checkpoints still catch it."""
    _fill(db, 4)
    service.create_checkpoint(db)
    db.commit()
    db.execute(text("UPDATE checkpoints SET merkle_root = :r"), {"r": "f" * 64})
    db.commit()
    result = ledger.verify(db)
    assert not result.ok
    assert result.first_bad_seq is None  # the chain itself is fine...
    assert result.checkpoints.ok is False  # ...but the checkpoint no longer matches
    assert result.checkpoints.first_bad_checkpoint_to_seq == 4


def test_witness_receives_and_cross_checks(db: Session, witness) -> None:  # type: ignore[no-untyped-def]
    _fill(db, 3)
    cp = service.create_checkpoint(db)
    db.commit()
    assert cp is not None and cp.witness_ack and cp.sent_to_witness_at
    assert len(witness.get("/checkpoints").json()) == 1
    result = ledger.verify(db)
    assert result.ok and result.checkpoints.witness_reachable is True

    # admin deletes the local checkpoint to hide history: the witness still has it
    db.execute(text("DELETE FROM checkpoints"))
    db.commit()
    result = ledger.verify(db)
    assert not result.ok and "missing locally" in (result.checkpoints.reason or "")


def test_witness_refuses_rewrites_and_strange_keys(db: Session, witness) -> None:  # type: ignore[no-untyped-def]
    _fill(db, 2)
    cp = service.create_checkpoint(db)
    db.commit()
    assert cp is not None
    good = {
        "from_seq": cp.from_seq,
        "to_seq": cp.to_seq,
        "merkle_root": cp.merkle_root,
        "signature": cp.signature,
        "public_key": __import__("app.core.security", fromlist=["x"]).public_key_b64(),
    }
    assert witness.post("/checkpoints", json=good).status_code == 200  # idempotent resend
    assert witness.post("/checkpoints", json=good | {"merkle_root": "a" * 64}).status_code == 400
    import base64

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    other = Ed25519PrivateKey.generate()
    msg = chain.canonical_json({"from_seq": 1, "to_seq": 2, "merkle_root": "b" * 64})
    forged = {
        "from_seq": 1,
        "to_seq": 2,
        "merkle_root": "b" * 64,
        "signature": base64.b64encode(other.sign(msg)).decode(),
        "public_key": base64.b64encode(
            other.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode(),
    }
    assert witness.post("/checkpoints", json=forged).status_code == 403


def test_failed_request_rolls_back_state_and_event(db: Session) -> None:
    """Rule 3: the state change and its ledger event share one transaction."""
    from app.db.session import get_db

    gen = get_db()
    s = next(gen)
    s.add(
        models.Exam(
            code="X", name="x", starts_at=__import__("app.core.clock", fromlist=["x"]).now()
        )
    )
    ledger.append(s, None, "test.create", "exam", "X", {})
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("route failed after writing"))
    assert db.query(models.LedgerEvent).count() == 0
    assert db.query(models.Exam).count() == 0


def test_events_for_returns_object_history(db: Session) -> None:
    _fill(db, 5)
    rows = ledger.events_for(db, ["obj-1", "obj-3"])
    assert [r.object_id for r in rows] == ["obj-1", "obj-3"]
