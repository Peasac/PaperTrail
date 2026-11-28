"""SealChain cross-module contracts (PLAN section 5) available from day one."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import sign_qr
from app.db import models
from app.seals.alerts import alert_schema, raise_alert
from app.seals.service import handlers_for_packet, packet_status


def test_raise_alert_writes_ledger_event(seeded: Session) -> None:
    t07 = seeded.query(models.User).filter_by(code="T-07").one()
    a = raise_alert(
        seeded, "rough_sheet_mismatch", "amber", "2 rough sheets not returned", user_id=t07.id
    )
    seeded.commit()
    ev = seeded.query(models.LedgerEvent).filter_by(type="seals.alert").one()
    assert ev.object_id == str(a.id) and ev.payload["kind"] == "rough_sheet_mismatch"
    out = alert_schema(seeded, a)
    assert out.user_code == "T-07" and out.severity_label == "Amber: check now"


def test_raise_alert_dedupes(seeded: Session) -> None:
    a = raise_alert(seeded, "missed_scan", "amber", "m", dedupe_key="missed:E-1:2")
    b = raise_alert(seeded, "missed_scan", "amber", "m", dedupe_key="missed:E-1:2")
    assert a.id == b.id
    assert seeded.query(models.LedgerEvent).filter_by(type="seals.alert").count() == 1


def test_raise_alert_rejects_unknown_kind_and_severity(seeded: Session) -> None:
    with pytest.raises(ValueError):
        raise_alert(seeded, "guilty_person", "red", "x")
    with pytest.raises(ValueError):
        raise_alert(seeded, "missed_scan", "purple", "x")


def test_packet_status_and_handlers(seeded: Session) -> None:
    centre = seeded.query(models.Site).filter_by(code="C212").one()
    o1 = seeded.query(models.User).filter_by(code="O-01").one()
    now = clock.now()
    seeded.add(
        models.Packet(
            id="E-4471",
            type="envelope",
            centre_site_id=centre.id,
            qr_payload=sign_qr("E-4471"),
            status="at_centre",
        )
    )
    seeded.flush()
    arrive = models.RouteCheckpoint(
        packet_id="E-4471",
        seq=1,
        name="Arrive centre",
        lat=centre.lat,
        lng=centre.lng,
        window_start=now - timedelta(hours=1),
        window_end=now + timedelta(minutes=5),
    )
    opening = models.RouteCheckpoint(
        packet_id="E-4471",
        seq=2,
        name="Open at centre",
        lat=centre.lat,
        lng=centre.lng,
        window_start=now + timedelta(minutes=60),
        window_end=now + timedelta(minutes=90),
        kind="open",
        required_scanners=2,
    )
    seeded.add_all([arrive, opening])
    seeded.flush()
    seeded.add(
        models.Scan(
            packet_id="E-4471",
            checkpoint_id=arrive.id,
            user_id=o1.id,
            device_id="phone-1",
            qr_payload=sign_qr("E-4471"),
            lat=centre.lat,
            lng=centre.lng,
            accuracy_m=12,
            device_time=now,
            sig_valid=True,
        )
    )
    seeded.commit()

    ps = packet_status(seeded, "E-4471")
    assert ps.centre_id == "C212" and ps.status == "at_centre" and ps.status_label == "At centre"
    assert [s.done for s in ps.route] == [True, False]
    assert ps.next_checkpoint and ps.next_checkpoint.name == "Open at centre"
    assert ps.last_scan and ps.last_scan.user_code == "O-01"

    raise_alert(seeded, "single_official", "red", "Opened by one official", packet_id="E-4471")
    assert packet_status(seeded, "E-4471").status == "alert"

    hs = handlers_for_packet(seeded, "E-4471")
    assert [(h.user_code, h.checkpoint_names) for h in hs] == [("O-01", ["Arrive centre"])]
