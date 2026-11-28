"""SealChain service. `packet_status` and `handlers_for_packet` are cross-module
contracts (PLAN section 5) used by Attribution's booklet path.

Packet generation, scans and the HQ map routes land in the SealChain PR.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import schemas
from app.core.clock import now, to_utc
from app.db import models


def _has_open_alert(db: Session, packet_id: str) -> bool:
    q = select(models.Alert.id).where(
        models.Alert.packet_id == packet_id,
        models.Alert.severity == "red",
        models.Alert.acknowledged_at.is_(None),
    )
    return db.scalar(q.limit(1)) is not None


def packet_status(db: Session, packet_id: str) -> schemas.PacketStatus:
    packet = db.get(models.Packet, packet_id)
    if packet is None:
        raise LookupError(f"packet {packet_id} not found")
    centre = db.get(models.Site, packet.centre_site_id)
    checkpoints = list(
        db.scalars(
            select(models.RouteCheckpoint)
            .where(models.RouteCheckpoint.packet_id == packet_id)
            .order_by(models.RouteCheckpoint.seq)
        )
    )
    scans = list(
        db.scalars(
            select(models.Scan)
            .where(models.Scan.packet_id == packet_id, models.Scan.sig_valid.is_(True))
            .order_by(models.Scan.server_time)
        )
    )
    done_ids = {s.checkpoint_id for s in scans if s.checkpoint_id}
    names = {c.id: c.name for c in checkpoints}

    last_scan = None
    if scans:
        s = scans[-1]
        user = db.get(models.User, s.user_id)
        last_scan = schemas.LastScan(
            lat=s.lat,
            lng=s.lng,
            at=s.server_time,
            checkpoint_name=names.get(s.checkpoint_id) if s.checkpoint_id else None,
            user_code=user.code if user else "?",
        )

    current = now()
    upcoming = [c for c in checkpoints if c.id not in done_ids and to_utc(c.window_end) >= current]
    next_cp = (
        schemas.NextCheckpoint(
            name=upcoming[0].name,
            window_start=upcoming[0].window_start,
            window_end=upcoming[0].window_end,
        )
        if upcoming
        else None
    )

    status = "alert" if _has_open_alert(db, packet_id) else packet.status
    return schemas.PacketStatus(
        packet_id=packet.id,
        type=packet.type,  # type: ignore[arg-type]
        parent_id=packet.parent_id,
        centre_id=centre.code if centre else "?",
        centre_name=centre.name if centre else "?",
        status=status,  # type: ignore[arg-type]
        status_label=schemas.PACKET_STATUS_LABELS[status],
        last_scan=last_scan,
        next_checkpoint=next_cp,
        route=[
            schemas.RouteStop(
                seq=c.seq,
                name=c.name,
                lat=c.lat,
                lng=c.lng,
                radius_m=c.radius_m,
                window_start=c.window_start,
                window_end=c.window_end,
                kind=c.kind,  # type: ignore[arg-type]
                required_scanners=c.required_scanners,
                done=c.id in done_ids,
            )
            for c in checkpoints
        ],
    )


def handlers_for_packet(db: Session, packet_id: str) -> list[schemas.Handler]:
    """Everyone who scanned this packet (or its container), first scan first."""
    packet = db.get(models.Packet, packet_id)
    if packet is None:
        raise LookupError(f"packet {packet_id} not found")
    ids = [packet_id] + ([packet.parent_id] if packet.parent_id else [])
    rows = db.execute(
        select(models.Scan, models.User, models.RouteCheckpoint.name)
        .join(models.User, models.User.id == models.Scan.user_id)
        .outerjoin(models.RouteCheckpoint, models.RouteCheckpoint.id == models.Scan.checkpoint_id)
        .where(models.Scan.packet_id.in_(ids))
        .order_by(models.Scan.server_time)
    ).all()
    by_user: dict[str, dict] = {}
    for scan, user, cp_name in rows:
        h = by_user.setdefault(
            user.code,
            {
                "user_code": user.code,
                "role": user.role,
                "first_scan_at": scan.server_time,
                "last_scan_at": scan.server_time,
                "checkpoint_names": [],
            },
        )
        h["last_scan_at"] = scan.server_time
        if cp_name and cp_name not in h["checkpoint_names"]:
            h["checkpoint_names"].append(cp_name)
    return [schemas.Handler(**h) for h in by_user.values()]
