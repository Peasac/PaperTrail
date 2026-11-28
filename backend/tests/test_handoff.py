"""Handoff receipts: setter -> translator -> approver, both sides confirm a hash."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compiler import service as compiler
from app.db import models
from app.dna.content import seal
from app.dna.loader import seed_all
from app.handoff import service
from app.main import create_app
from app.seals.generator import seed_chain
from tests.conftest import login


@pytest.fixture
def full(seeded: Session) -> Session:
    seed_chain(seeded)
    seed_all(seeded)
    seeded.commit()
    return seeded


@pytest.fixture
def api(full: Session) -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def test_seed_leaves_one_block_waiting_and_out_of_the_pool(full: Session) -> None:
    ready = service.ready_blocks(full)
    assert len(ready) == len(service.blocks(full)) - 1
    assert service.PENDING_BLOCK not in ready
    pool_blocks = {
        q.block_id for q in full.scalars(select(models.Question)) if str(q.id) in
        {i.id for i in compiler.items(full)}
    }  # fmt: skip
    assert service.PENDING_BLOCK not in pool_blocks


def test_receiving_puts_the_block_in_the_pool(api: TestClient, full: Session) -> None:
    o2 = login(api, "official", "O-02")
    out = api.get("/api/handoffs", headers=o2).json()
    waiting = [r for r in out["rows"] if r["status"] == "sent"]
    assert [r["block_id"] for r in waiting] == [service.PENDING_BLOCK]
    assert all("text" not in r for r in out["rows"])
    # the other approver cannot confirm it
    r = api.post(
        f"/api/handoffs/{waiting[0]['id']}/receive", headers=login(api, "official", "O-01")
    )
    assert r.status_code == 409
    r = api.post(f"/api/handoffs/{waiting[0]['id']}/receive", headers=o2)
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["handoff"]["received_seq"] > r.json()["handoff"]["sent_seq"]
    full.expire_all()
    assert service.PENDING_BLOCK in service.ready_blocks(full)
    types = [
        e.type
        for e in full.scalars(
            select(models.LedgerEvent)
            .where(models.LedgerEvent.object_id == waiting[0]["id"])
            .order_by(models.LedgerEvent.seq)
        )
    ]
    assert types == ["handoff.send", "handoff.receive"]


def test_content_changed_after_sending_is_returned(full: Session) -> None:
    # a fresh handoff: undo the pending block's approver step and its translator step
    for h in full.scalars(
        select(models.Handoff).where(models.Handoff.block_id == service.PENDING_BLOCK)
    ):
        full.delete(h)
    full.flush()
    setter = service._holders(full, "set")[service.PENDING_BLOCK]
    translator = service._holders(full, "translate")[service.PENDING_BLOCK]
    h = service.send(full, setter, service.PENDING_BLOCK)
    # someone edits a question in the block after it was sent
    q = full.scalar(
        select(models.Question).where(models.Question.block_id == service.PENDING_BLOCK)
    )
    assert q is not None
    q.ciphertext, q.nonce, q.wrapped_key = seal(
        {"text": "changed", "options": [], "answer": 0, "numbers": []}
    )
    full.flush()
    h2, ok = service.receive(full, translator, h.id)
    assert ok is False and h2.status == "returned"
    # the sender sends again and this time the hashes match
    h3 = service.send(full, setter, service.PENDING_BLOCK)
    _, ok = service.receive(full, translator, h3.id)
    assert ok is True


def test_only_the_holder_can_send_and_order_is_kept(api: TestClient) -> None:
    # S-01 sets blocks 1-2, which are already handed on
    r = api.post(
        "/api/handoffs/send", headers=login(api, "setter", "S-01"), json={"block_id": "PHY-B01"}
    )
    assert r.status_code == 409 and "already" in r.json()["detail"]["message"]
    # S-01 does not hold block 5
    r = api.post(
        "/api/handoffs/send", headers=login(api, "setter", "S-01"), json={"block_id": "PHY-B05"}
    )
    assert r.status_code == 409 and "neither" in r.json()["detail"]["message"]
    # a translator may hand a block only to a paper approver
    r = api.post(
        "/api/handoffs/send",
        headers=login(api, "translator", "T-07"),
        json={"block_id": "PHY-B20", "to_code": "O-03"},
    )
    assert r.status_code == 409
