"""SealChain: physical chain, scans and every alert rule on a crafted scenario (CLAUDE.md)."""

from __future__ import annotations

import io
from collections import Counter
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.security import b64u_encode, sign_qr
from app.db import models
from app.seals import alerts as engine
from app.seals import generator, service
from tests.conftest import login


def _site(db: Session, code: str) -> models.Site:
    return db.query(models.Site).filter_by(code=code).one()


def _photo(color: str = "#7a5a3a") -> bytes:
    """A small test image standing in for a phone photo of a seal."""
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(buf, "PNG")
    return buf.getvalue()


def _scan(client: TestClient, headers: dict[str, str], packet: str, site: models.Site, **extra):  # type: ignore[no-untyped-def]
    data = {
        "qr_payload": extra.pop("qr", sign_qr(packet)),
        "lat": str(extra.pop("lat", site.lat)),
        "lng": str(extra.pop("lng", site.lng)),
        "accuracy_m": "10",
        "device_time": clock.iso(extra.pop("device_time", clock.real_now())),
        "device_id": "test-phone",
        **{
            k: str(v).lower() if isinstance(v, bool) else str(v)
            for k, v in extra.items()
            if k != "photo"
        },
    }
    files = {"photo": ("seal.png", extra["photo"], "image/png")} if "photo" in extra else None
    return client.post("/api/scans", data=data, files=files, headers=headers)


@pytest.fixture
def chain(seeded: Session) -> Session:
    generator.seed_chain(seeded)
    seeded.commit()
    return seeded


def _kinds(client: TestClient, h: dict[str, str]) -> Counter[str]:
    return Counter(a["kind"] for a in client.get("/api/alerts", headers=h).json())


# --------------------------------------------------------------------------- data


def test_seed_builds_the_demo_chain(chain: Session) -> None:
    packets = chain.query(models.Packet).all()
    assert Counter(p.type for p in packets) == {"container": 6, "envelope": 30}
    e = service.packet_status(chain, "E-4471")
    assert e.centre_id == "C212" and e.parent_id == "C-01"
    # container scans cover seq 1-3, the envelope was scanned out at the centre
    assert [r.done for r in e.route] == [True, True, True, True, False]
    assert e.next_checkpoint and e.next_checkpoint.name == "Open at centre"
    statuses = Counter(p.status for p in service.all_statuses(chain))
    assert statuses["in_transit"] == 12 and statuses["at_centre"] == 24
    assert engine.evaluate(chain) == []  # a clean start: no alerts
    assert ledger.verify(chain, use_witness=False).ok
    assert generator.seed_chain(chain) == {"packets": 0, "scans": 0}  # idempotent


def test_engine_is_idempotent(chain: Session) -> None:
    clock.advance(200)
    first = engine.evaluate(chain)
    assert first and engine.evaluate(chain) == []


# --------------------------------------------------------------------------- scans


def test_story_b_opened_early_by_one_official(client: TestClient, chain: Session) -> None:
    """E-4471 opened 50+ minutes before its window by one official."""
    h = login(client, "official", "O-02")
    r = _scan(client, h, "E-4471", _site(chain, "C212"))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["sig_valid"] and body["checkpoint_name"] == "Open at centre"
    assert [a["kind"] for a in body["alerts_raised"]] == ["opened_early"]
    assert "min before its window" in body["alerts_raised"][0]["message"]
    # the second official never comes: after the grace period
    admin = login(client, "admin")
    r = client.post("/api/demo/clock", json={"action": "advance", "minutes": 3}, headers=admin)
    assert "single_official" in [a["kind"] for a in r.json()["alerts_raised"]]
    st = client.get("/api/packets/E-4471", headers=admin).json()
    assert st["status"] == "alert" and st["status_label"] == "Alert"
    assert [hd["user_code"] for hd in st["handlers"]][-1] == "O-02"


def test_two_officials_open_cleanly_then_a_rescan_is_a_duplicate(
    client: TestClient, chain: Session
) -> None:
    admin = login(client, "admin")
    client.post(
        "/api/demo/clock", json={"action": "advance", "minutes": 100}, headers=admin
    )  # in window
    c212 = _site(chain, "C212")
    a = _scan(client, login(client, "official", "O-01"), "E-4472", c212).json()
    b = _scan(client, login(client, "official", "O-02"), "E-4472", c212).json()
    assert a["checkpoint_name"] == b["checkpoint_name"] == "Open at centre"
    assert a["alerts_raised"] == [] and b["alerts_raised"] == []
    client.post("/api/demo/clock", json={"action": "advance", "minutes": 5}, headers=admin)
    assert "single_official" not in _kinds(client, admin)
    c = _scan(client, login(client, "official", "O-01"), "E-4472", c212).json()
    assert c["checkpoint_name"] is None
    assert [x["kind"] for x in c["alerts_raised"]] == ["duplicate_qr"]
    assert "after it was opened" in c["alerts_raised"][0]["message"]


def test_wrong_place(client: TestClient, chain: Session) -> None:
    c212 = _site(chain, "C212")
    r = _scan(client, login(client, "official"), "E-4473", c212, lat=c212.lat + 0.02).json()
    assert "wrong_place" in [a["kind"] for a in r["alerts_raised"]]


def test_duplicate_qr_by_impossible_speed(chain: Session) -> None:
    """The same envelope seen at two centres ~8 km apart within two minutes."""
    o1 = chain.query(models.User).filter_by(code="O-01").one()
    pkt = chain.get(models.Packet, "E-4474")
    assert pkt is not None
    c212, c214 = _site(chain, "C212"), _site(chain, "C214")
    t = clock.now()
    service.record_scan(chain, o1, pkt.qr_payload, c214.lat, c214.lng, 10, t, "x", server_time=t)
    _, raised = service.record_scan(
        chain,
        o1,
        pkt.qr_payload,
        c212.lat,
        c212.lng,
        10,
        t,
        "y",
        server_time=t + timedelta(minutes=2),
    )
    assert "duplicate_qr" in [a.kind for a in raised]


def test_invalid_signature(client: TestClient, chain: Session) -> None:
    h = login(client, "official")
    forged = b64u_encode(b"E-4471") + ".AAAAAAAAAAAAAA"
    r = _scan(client, h, "E-4471", _site(chain, "C212"), qr=forged).json()
    assert r["sig_valid"] is False and r["packet_id"] is None
    assert [a["kind"] for a in r["alerts_raised"]] == ["invalid_signature"]


def test_missed_scans_and_opening_not_scanned(client: TestClient, chain: Session) -> None:
    admin = login(client, "admin")
    # past the centre-arrival window (T-75): the two containers still on the road and
    # the envelope that was never scanned out; the containers' envelopes are covered
    r = client.post("/api/demo/clock", json={"action": "advance", "minutes": 50}, headers=admin)
    missed = sorted(a["packet_id"] for a in r.json()["alerts_raised"] if a["kind"] == "missed_scan")
    assert missed == ["C-04", "C-06", "E-4480"]
    assert all(a["severity"] == "amber" for a in r.json()["alerts_raised"])
    assert "Unverified" in r.json()["alerts_raised"][0]["message"]
    # 14 minutes before the exam: every unopened envelope raises a red alert
    r = client.post("/api/demo/clock", json={"action": "advance", "minutes": 56}, headers=admin)
    not_opened = [a for a in r.json()["alerts_raised"] if a["kind"] == "opening_not_scanned"]
    assert len(not_opened) == 30 and not_opened[0]["severity"] == "red"


def test_late_sync_and_seal_photo(client: TestClient, chain: Session) -> None:
    h = login(client, "official")
    old = clock.real_now() - timedelta(minutes=12)
    r = _scan(
        client,
        h,
        "E-4475",
        _site(chain, "C212"),
        queued_offline=True,
        device_time=old,
        photo=_photo(),
    ).json()
    assert r["late_sync"] is True
    admin = login(client, "admin")
    scans = client.get("/api/packets/E-4475", headers=admin).json()["scans"]
    scan = next(x for x in scans if x["photo_url"])  # listed by when they happened
    photo = client.get(scan["photo_url"], headers=admin)
    assert photo.status_code == 200 and photo.headers["content-type"] == "image/png"


def test_non_image_photo_is_rejected(client: TestClient, chain: Session) -> None:
    h = login(client, "official")
    r = _scan(client, h, "E-4476", _site(chain, "C212"), photo=b"<html>not an image</html>")
    assert r.status_code == 400


def test_roles(client: TestClient, chain: Session) -> None:
    assert _scan(client, login(client, "setter"), "E-4471", _site(chain, "C212")).status_code == 403
    assert client.get("/api/packets/status", headers=login(client, "translator")).status_code == 403


def test_status_alerts_ack_and_scans_list(client: TestClient, chain: Session) -> None:
    admin = login(client, "admin")
    st = client.get("/api/packets/status", headers=admin).json()
    assert len(st["packets"]) == 36 and st["packets"][0]["type"] == "container"
    client.post("/api/demo/clock", json={"action": "advance", "minutes": 50}, headers=admin)
    alerts = client.get("/api/alerts", params={"open_only": True}, headers=admin).json()
    assert len(alerts) == 3
    acked = client.post(
        f"/api/alerts/{alerts[0]['id']}/ack", json={"note": "van called"}, headers=admin
    )
    assert acked.json()["acknowledged_by"] == "HQ-01"
    assert len(client.get("/api/alerts", params={"open_only": True}, headers=admin).json()) == 2
    rows = client.get("/api/scans", params={"limit": 5}, headers=admin).json()
    assert len(rows) == 5 and rows[0]["packet_id"]


def test_labels_pdf(client: TestClient, chain: Session) -> None:
    r = client.get("/api/packets/labels.pdf", headers=login(client, "printer"))
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert (
        r.content.count(b"/Type /Page\n") + r.content.count(b"/Type /Page ") >= 2
    )  # 36 labels, 21 a page


# --------------------------------------------------------------------------- legal hold


def test_red_alert_places_legal_holds(client: TestClient, chain: Session) -> None:
    h = login(client, "official", "O-02")
    r = _scan(client, h, "E-4471", _site(chain, "C212")).json()
    assert r["alerts_raised"][0]["severity"] == "red"
    admin = login(client, "admin")
    holds = client.get("/api/ledger/holds", headers=admin).json()
    kinds = Counter(x["object_type"] for x in holds)
    # packet, alert, a CCTV window at C212, and every scan of E-4471 and its container C-01
    assert kinds["packet"] == 1 and kinds["alert"] == 1 and kinds["cctv_window"] == 1
    assert kinds["scan"] == len(service.packet_scans(chain, "E-4471")) + len(
        service.packet_scans(chain, "C-01")
    )
    cctv = next(x for x in holds if x["object_type"] == "cctv_window")
    assert cctv["object_id"].startswith("C212:") and "keep CCTV footage" in cctv["reason"]
    assert ledger.is_on_hold(chain, "packet", "E-4471")
    events = client.get("/api/ledger", params={"type": "ledger.legal_hold"}, headers=admin).json()
    assert len(events["events"]) == 1


def test_amber_alerts_place_no_hold_and_holds_are_not_repeated(
    client: TestClient, chain: Session
) -> None:
    admin = login(client, "admin")
    client.post(
        "/api/demo/clock", json={"action": "advance", "minutes": 50}, headers=admin
    )  # amber only
    assert client.get("/api/ledger/holds", headers=admin).json() == []
    h = login(client, "official", "O-02")
    _scan(client, h, "E-4471", _site(chain, "C212"))
    first = len(client.get("/api/ledger/holds", headers=admin).json())
    client.post(
        "/api/demo/clock", json={"action": "advance", "minutes": 3}, headers=admin
    )  # single official
    after = client.get("/api/ledger/holds", headers=admin).json()
    # the second red alert on the same packet adds its own alert and CCTV window, no duplicates
    assert len(after) == first + 2
    assert Counter(x["object_type"] for x in after)["packet"] == 1
    assert client.get("/api/ledger/holds", headers=login(client, "official")).status_code == 403


# --------------------------------------------------------------------------- offline scans
# Scans are judged by when they happened (scanned_at), not when they reached the server.


def _user(db: Session, code: str) -> models.User:
    return db.query(models.User).filter_by(code=code).one()


def test_offline_scans_synced_together_are_not_a_copied_qr(chain: Session) -> None:
    """(a) Two offline scans ~5 km apart, made 40 minutes apart, synced in one go.
    E-4480 was never scanned out at its centre, so both scans land on its route."""
    o1 = _user(chain, "O-01")
    pkt = chain.get(models.Packet, "E-4480")
    assert pkt is not None
    c212 = chain.get(models.Site, pkt.centre_site_id)
    assert c212 is not None
    recv = clock.now()
    real = clock.real_now()
    first, _ = service.record_scan(
        chain, o1, pkt.qr_payload, c212.lat + 0.045, c212.lng, 10,
        real - timedelta(minutes=45), "p", queued_offline=True, server_time=recv,
    )  # fmt: skip
    second, raised = service.record_scan(
        chain, o1, pkt.qr_payload, c212.lat, c212.lng, 10,
        real - timedelta(minutes=5), "p", queued_offline=True, server_time=recv,
    )  # fmt: skip
    assert first.device_time_trusted and second.device_time_trusted
    gap = clock.to_utc(second.scanned_at) - clock.to_utc(first.scanned_at)
    assert gap == timedelta(minutes=40)
    assert clock.to_utc(first.server_time) == clock.to_utc(second.server_time) == recv
    assert "duplicate_qr" not in [a.kind for a in raised + engine.evaluate(chain)]


def test_live_copied_qr_is_still_caught(chain: Session) -> None:
    """(b) Two live scans ~5 km apart within one minute: a red duplicate_qr."""
    o1, o2 = _user(chain, "O-01"), _user(chain, "O-02")
    pkt = chain.get(models.Packet, "E-4474")
    assert pkt is not None
    c212 = _site(chain, "C212")
    t = clock.now()
    service.record_scan(
        chain, o1, pkt.qr_payload, c212.lat + 0.045, c212.lng, 10, t, "x", server_time=t
    )
    _, raised = service.record_scan(
        chain, o2, pkt.qr_payload, c212.lat, c212.lng, 10, t, "y",
        server_time=t + timedelta(minutes=1),
    )  # fmt: skip
    dup = [a for a in raised if a.kind == "duplicate_qr"]
    assert dup and dup[0].severity == "red"


def test_offline_opening_before_its_window_is_still_early(
    client: TestClient, chain: Session
) -> None:
    """(c) An opening scan made before the window, queued offline, synced inside it."""
    admin = login(client, "admin")
    client.post("/api/demo/clock", json={"action": "advance", "minutes": 100}, headers=admin)
    window = next(c for c in service.checkpoints_of(chain, "E-4471") if c.kind == "open")
    assert clock.to_utc(window.window_start) <= clock.now()  # synced inside the window
    # the phone scanned 100 real minutes ago, i.e. at demo time "now - 100 min"
    r = _scan(
        client,
        login(client, "official", "O-02"),
        "E-4471",
        _site(chain, "C212"),
        queued_offline=True,
        device_time=clock.real_now() - timedelta(minutes=100),
    ).json()
    assert r["device_time_trusted"] is True and r["checkpoint_name"] == "Open at centre"
    assert "opened_early" in [a["kind"] for a in r["alerts_raised"]]
    scan = client.get("/api/packets/E-4471", headers=admin).json()["scans"][0]
    assert scan["scanned_at"] < scan["server_time"]  # shown as "received at"


@pytest.mark.parametrize("bad", [timedelta(days=-3), timedelta(hours=5)])
def test_nonsense_device_time_falls_back_to_receive_time(
    client: TestClient, chain: Session, bad: timedelta
) -> None:
    """(d) A phone clock days behind or hours ahead is not believed."""
    r = _scan(
        client,
        login(client, "official"),
        "E-4476",
        _site(chain, "C212"),
        queued_offline=True,
        device_time=clock.real_now() + bad,
    ).json()
    assert r["device_time_trusted"] is False
    admin = login(client, "admin")
    scan = client.get("/api/packets/E-4476", headers=admin).json()["scans"][0]
    assert scan["device_time_trusted"] is False and scan["scanned_at"] == scan["server_time"]
    assert "duplicate_qr" not in [a["kind"] for a in r["alerts_raised"]]


def test_concurrent_scans_do_not_lock_up(client: TestClient, chain: Session) -> None:
    """Four scans at once (a phone syncing its queue). The route must not block the
    event loop while another request holds the ledger lock (that hung on PostgreSQL)."""
    from concurrent.futures import ThreadPoolExecutor

    h = login(client, "official", "O-01")
    c212 = _site(chain, "C212")
    packets = ["E-4472", "E-4473", "E-4475", "E-4476"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_scan, client, h, p, c212) for p in packets]
        codes = [f.result(timeout=60).status_code for f in futures]
    assert codes == [200, 200, 200, 200]
    assert ledger.verify(chain, use_witness=False).ok
