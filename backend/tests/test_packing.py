"""Press packing station: booklets scanned into their envelope, then sealed."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import sign_qr
from app.db import models
from app.dna.loader import seed_all
from app.main import create_app
from app.seals import packing
from app.seals.alerts import evaluate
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


def test_seeded_envelopes_left_the_press_sealed(full: Session) -> None:
    envs = list(full.scalars(select(models.Packet).where(models.Packet.type == "envelope")))
    assert envs and all(e.packed_at is not None for e in envs)
    assert all(r["sealed"] and r["packed"] == r["planned"] == 30 for r in packing.envelopes(full))
    # no unpacked-dispatch alert on the seeded chain
    evaluate(full)
    assert not full.scalar(select(models.Alert.id).where(models.Alert.kind == "unpacked_dispatch"))


def test_pack_refuse_and_seal_a_reserve_envelope(api: TestClient, full: Session) -> None:
    h = login(api, "printer", "P-01")
    r = api.post("/api/press/reserve", headers=h)
    assert r.status_code == 201
    env = r.json()["envelope_id"]
    assert r.json()["planned"] == 30 and r.json()["packed"] == 0
    base = f"/api/press/envelopes/{env}"

    def demo(kind: str) -> dict:
        out = api.post(f"{base}/demo-scan", headers=h, json={"kind": kind})
        assert out.status_code == 200, out.text
        return out.json()

    assert demo("next")["scan"]["result"] == "packed"
    assert demo("again")["scan"]["result"] == "duplicate"
    other = demo("other")
    assert other["scan"]["result"] == "wrong_envelope" and "belongs in" in other["message"]
    assert demo("forged")["scan"]["result"] == "bad_qr"
    # an envelope's own QR is not a booklet
    r = api.post(f"{base}/pack", headers=h, json={"qr_payload": sign_qr("E-4471")})
    assert r.json()["scan"]["result"] == "not_planned"
    # sealing early is refused
    r = api.post(f"{base}/seal", headers=h)
    assert r.status_code == 409 and "missing 29 of 30" in r.json()["detail"]["message"]
    for _ in range(28):
        demo("next")
    assert "ready to seal" in demo("rest")["message"]
    r = api.post(f"{base}/seal", headers=h)
    assert r.status_code == 200 and r.json()["sealed"] is True
    # sealed: nothing more goes in
    r = api.post(f"{base}/demo-scan", headers=h, json={"kind": "next"})
    assert r.status_code == 409
    # every scan and the seal are in the ledger
    full.expire_all()
    types = list(
        full.scalars(
            select(models.LedgerEvent.type)
            .where(models.LedgerEvent.object_id == env)
            .order_by(models.LedgerEvent.seq)
        )
    )
    assert types.count("seals.pack") == 34 and types[-1] == "seals.seal"
    assert types[0] == "seals.reserve"


def test_unsealed_envelope_scanned_on_route_raises_alert(full: Session) -> None:
    e = full.get(models.Packet, "E-4471")
    assert e is not None
    e.packed_at = None
    full.flush()
    alerts = evaluate(full, ["E-4471"])
    kinds = {a.kind for a in alerts}
    assert "unpacked_dispatch" in kinds
    msg = next(a.message for a in alerts if a.kind == "unpacked_dispatch")
    assert "never sealed at the press" in msg
