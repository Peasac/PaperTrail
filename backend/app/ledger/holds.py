"""Legal hold (guide module 4): a red alert marks related records "do not delete".

Held: the packet, every scan of it (and of its container), the alert itself, a
linked leak item, and the CCTV window at the place where it happened (one hour
either side of the alert). The CCTV entry tells the centre which footage to keep:
in the 2026 case the footage was overwritten before the case was registered.

Other modules check `is_on_hold(...)` before deleting or expiring anything.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core import clock
from app.db import models
from app.ledger.chain import append

CCTV_MARGIN = timedelta(hours=1)


def is_on_hold(db: Session, object_type: str, object_id: str) -> bool:
    q = select(models.LegalHold.id).where(
        models.LegalHold.object_type == object_type, models.LegalHold.object_id == str(object_id)
    )
    return db.scalar(q.limit(1)) is not None


def list_holds(db: Session, limit: int = 200) -> list[models.LegalHold]:
    q = select(models.LegalHold).order_by(models.LegalHold.created_at.desc()).limit(limit)
    return list(db.scalars(q))


def _hold(db: Session, object_type: str, object_id: str, reason: str, alert: models.Alert) -> bool:
    if is_on_hold(db, object_type, object_id):
        return False
    db.add(
        models.LegalHold(
            object_type=object_type,
            object_id=str(object_id)[:96],
            reason=reason,
            alert_id=alert.id,
            created_at=clock.now(),
        )
    )
    return True


def hold_for_alert(db: Session, alert: models.Alert) -> int:
    """Place holds for a red alert. Returns how many new holds were placed."""
    if alert.severity != "red":
        return 0
    reason = f"Red alert: {alert.kind.replace('_', ' ')}"
    placed = int(_hold(db, "alert", str(alert.id), reason, alert))

    if alert.leak_id:
        placed += _hold(db, "leak_item", str(alert.leak_id), reason, alert)

    packet = db.get(models.Packet, alert.packet_id) if alert.packet_id else None
    if packet is not None:
        placed += _hold(db, "packet", packet.id, reason, alert)
        ids = [packet.id] + ([packet.parent_id] if packet.parent_id else [])
        scans = list(
            db.scalars(
                select(models.Scan)
                .where(or_(*[models.Scan.packet_id == i for i in ids]))
                .order_by(models.Scan.server_time)
            )
        )
        for s in scans:
            placed += _hold(db, "scan", str(s.id), reason, alert)
        # CCTV at the place of the last scan of this packet, else its centre
        site = None
        last = next(
            (s for s in reversed(scans) if s.packet_id == packet.id and s.checkpoint_id), None
        )
        if last is not None:
            cp = db.get(models.RouteCheckpoint, last.checkpoint_id)
            site = db.get(models.Site, cp.site_id) if cp and cp.site_id else None
        site = site or db.get(models.Site, packet.centre_site_id)
        if site is not None:
            at = clock.to_utc(alert.created_at)
            start, end = clock.iso(at - CCTV_MARGIN)[:16], clock.iso(at + CCTV_MARGIN)[:16]
            window = f"{site.code}:{start}Z/{end}Z"
            placed += _hold(db, "cctv_window", window, f"{reason}: keep CCTV footage", alert)

    db.flush()
    if placed:
        append(
            db,
            None,
            "ledger.legal_hold",
            "alert",
            str(alert.id),
            {"holds": placed, "packet_id": alert.packet_id, "kind": alert.kind},
        )
    return placed
