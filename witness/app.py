"""Witness service: stands in for an outside auditor (ministry, CBI, court registry).

It receives signed ledger checkpoints from the PaperTrail backend and keeps its
own copy in a separate SQLite file. It never accepts a change to a checkpoint it
already holds, so even our own admin cannot quietly rewrite history.

    POST /checkpoints  {from_seq, to_seq, merkle_root, signature, public_key} -> {id, received_at}
    GET  /checkpoints  -> [{id, from_seq, to_seq, merkle_root, signature, received_at}]
    GET  /health

Trust: set WITNESS_TRUSTED_PUBKEY to pin the backend's Ed25519 public key.
If unset, the first key seen is pinned (trust on first use).

Run: uvicorn app:app --port 8100   (from the witness/ folder)
"""

from __future__ import annotations

import base64
import json
import os
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

SCHEMA = """
CREATE TABLE IF NOT EXISTS checkpoints (
    id TEXT PRIMARY KEY,
    from_seq INTEGER NOT NULL,
    to_seq INTEGER NOT NULL UNIQUE,
    merkle_root TEXT NOT NULL,
    signature TEXT NOT NULL,
    public_key TEXT NOT NULL,
    received_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class CheckpointIn(BaseModel):
    from_seq: int = Field(ge=1)
    to_seq: int = Field(ge=1)
    merkle_root: str = Field(min_length=64, max_length=64)
    signature: str
    public_key: str


class CheckpointOut(BaseModel):
    id: str
    from_seq: int
    to_seq: int
    merkle_root: str
    signature: str
    received_at: str


class Receipt(BaseModel):
    id: str
    received_at: str


def _message(from_seq: int, to_seq: int, root: str) -> bytes:
    # must match app.ledger.service._checkpoint_message in the backend
    body = {"from_seq": from_seq, "to_seq": to_seq, "merkle_root": root}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def _sig_ok(public_key_b64: str, signature_b64: str, msg: bytes) -> bool:
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
        key.verify(base64.b64decode(signature_b64), msg)
        return True
    except (InvalidSignature, ValueError):
        return False


def create_app(db_path: str | os.PathLike[str] | None = None) -> FastAPI:
    default = Path(__file__).resolve().parent / "data" / "witness.db"
    path = Path(db_path or os.environ.get("WITNESS_DB", default))
    path.parent.mkdir(parents=True, exist_ok=True)

    def connect() -> sqlite3.Connection:
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn

    with connect() as conn:
        conn.executescript(SCHEMA)

    app = FastAPI(title="PaperTrail Witness", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/checkpoints", response_model=Receipt)
    def receive(cp: CheckpointIn) -> Receipt:
        if cp.to_seq < cp.from_seq:
            raise HTTPException(400, "to_seq must be >= from_seq")
        if not _sig_ok(
            cp.public_key, cp.signature, _message(cp.from_seq, cp.to_seq, cp.merkle_root)
        ):
            raise HTTPException(400, "signature does not verify")
        with connect() as conn:
            pinned = os.environ.get("WITNESS_TRUSTED_PUBKEY") or (
                (r := conn.execute("SELECT value FROM meta WHERE key='pubkey'").fetchone())
                and r["value"]
            )
            if pinned and pinned != cp.public_key:
                raise HTTPException(403, "public key does not match the pinned backend key")
            if not pinned:
                conn.execute("INSERT INTO meta(key, value) VALUES ('pubkey', ?)", (cp.public_key,))
            existing = conn.execute(
                "SELECT * FROM checkpoints WHERE to_seq = ?", (cp.to_seq,)
            ).fetchone()
            if existing:
                if existing["merkle_root"] != cp.merkle_root or existing["from_seq"] != cp.from_seq:
                    raise HTTPException(
                        409, "a different checkpoint for this range is already held"
                    )
                return Receipt(id=existing["id"], received_at=existing["received_at"])
            cid = str(uuid.uuid4())
            received = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                "INSERT INTO checkpoints VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    cid,
                    cp.from_seq,
                    cp.to_seq,
                    cp.merkle_root,
                    cp.signature,
                    cp.public_key,
                    received,
                ),
            )
        return Receipt(id=cid, received_at=received)

    @app.get("/checkpoints", response_model=list[CheckpointOut])
    def list_checkpoints() -> list[CheckpointOut]:
        with connect() as conn:
            rows = conn.execute("SELECT * FROM checkpoints ORDER BY to_seq").fetchall()
        return [
            CheckpointOut(
                id=r["id"],
                from_seq=r["from_seq"],
                to_seq=r["to_seq"],
                merkle_root=r["merkle_root"],
                signature=r["signature"],
                received_at=r["received_at"],
            )
            for r in rows
        ]

    return app


app = create_app()
