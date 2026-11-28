"""SealChain service. Owner: P1.

`packet_status` and `handlers_for_packet` are cross-module contracts (PLAN
section 5). Everything a scan does goes through `record_scan`, whether it comes
from a phone (POST /scans) or from the demo history in `generator.py`.
"""

from __future__ import annotations

import io
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock, schemas
from app.core.config import settings
from app.core.security import verify_qr
from app.db import models

COVERED_BY_CONTAINER = {1, 2, 3}  # see generator.py
OPEN_GROUP = timedelta(minutes=10)  # second official may join an opening within this time
LATE_SYNC_AFTER = timedelta(minutes=2)
# an offline scan's device time is believed if it is at most this far before the
# server received it, and not after it (a little phone-clock drift is tolerated)
OFFLINE_MAX_AGE = timedelta(hours=12)
DEVICE_CLOCK_SKEW = timedelta(minutes=2)
MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png", b"RIFF": "webp"}


# --------------------------------------------------------------------------- reading


def checkpoints_of(db: Session, packet_id: str) -> list[models.RouteCheckpoint]:
    return list(
        db.scalars(
            select(models.RouteCheckpoint)
            .where(models.RouteCheckpoint.packet_id == packet_id)
            .order_by(models.RouteCheckpoint.seq)
        )
    )


def valid_scans(db: Session, packet_id: str) -> list[models.Scan]:
    return list(
        db.scalars(
            select(models.Scan)
            .where(models.Scan.packet_id == packet_id, models.Scan.sig_valid.is_(True))
            .order_by(models.Scan.scanned_at, models.Scan.server_time)
        )
    )


def scanned_seqs(db: Session, packet: models.Packet) -> set[int]:
    """Checkpoint seqs with at least one valid scan, including a container's cover."""
    seqs: set[int] = set()
    cps = {c.id: c.seq for c in checkpoints_of(db, packet.id)}
    for s in valid_scans(db, packet.id):
        if s.checkpoint_id in cps:
            seqs.add(cps[s.checkpoint_id])
    if packet.parent_id:
        parent = db.get(models.Packet, packet.parent_id)
        if parent is not None:
            seqs |= scanned_seqs(db, parent) & COVERED_BY_CONTAINER
    return seqs


def open_scans(db: Session, packet: models.Packet) -> list[models.Scan]:
    opens = {c.id for c in checkpoints_of(db, packet.id) if c.kind == "open"}
    return [s for s in valid_scans(db, packet.id) if s.checkpoint_id in opens]


def next_checkpoint(
    db: Session, packet: models.Packet, at: datetime, user_id: uuid.UUID | None = None
) -> models.RouteCheckpoint | None:
    """The checkpoint a scan at time `at` belongs to, or None if the route is complete.

    A second (third...) official joining an opening within OPEN_GROUP of the
    first opening scan is matched to the same opening checkpoint.
    """
    done = scanned_seqs(db, packet)
    for cp in checkpoints_of(db, packet.id):
        if cp.seq not in done:
            return cp
        if cp.kind == "open":
            group = open_scans(db, packet)
            scanners = {s.user_id for s in group}
            first = clock.to_utc(group[0].scanned_at) if group else None
            if (
                first is not None
                and len(scanners) < cp.required_scanners
                and user_id not in scanners
                and clock.to_utc(at) - first <= OPEN_GROUP
            ):
                return cp
    return None


def _code(db: Session, user_id: uuid.UUID | None) -> str:
    if user_id is None:
        return "?"
    u = db.get(models.User, user_id)
    return u.code if u else "?"


def packet_status(db: Session, packet_id: str) -> schemas.PacketStatus:
    """Contract (PLAN section 5): one packet's live status for the map and attribution."""
    packet = db.get(models.Packet, packet_id)
    if packet is None:
        raise LookupError(f"packet {packet_id} not found")
    centre = db.get(models.Site, packet.centre_site_id)
    cps = checkpoints_of(db, packet_id)
    done = scanned_seqs(db, packet)
    names = {c.id: c.name for c in cps}
    scans = valid_scans(db, packet_id)
    now = clock.now()

    last_scan = None
    if scans:
        s = scans[-1]
        last_scan = schemas.LastScan(
            lat=s.lat,
            lng=s.lng,
            at=s.scanned_at,
            checkpoint_name=names.get(s.checkpoint_id) if s.checkpoint_id else None,
            user_code=_code(db, s.user_id),
        )
    elif packet.parent_id:
        # inside its container: show the container's last position
        parent_scans = valid_scans(db, packet.parent_id)
        if parent_scans:
            s = parent_scans[-1]
            last_scan = schemas.LastScan(
                lat=s.lat,
                lng=s.lng,
                at=s.scanned_at,
                checkpoint_name="in container " + packet.parent_id,
                user_code=_code(db, s.user_id),
            )

    upcoming = [c for c in cps if c.seq not in done and clock.to_utc(c.window_end) >= now]
    next_cp = (
        schemas.NextCheckpoint(
            name=upcoming[0].name,
            window_start=upcoming[0].window_start,
            window_end=upcoming[0].window_end,
        )
        if upcoming
        else None
    )
    red_open = db.scalar(
        select(models.Alert.id)
        .where(
            models.Alert.packet_id == packet_id,
            models.Alert.severity == "red",
            models.Alert.acknowledged_at.is_(None),
        )
        .limit(1)
    )
    status = "alert" if red_open else packet.status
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
                done=c.seq in done,
            )
            for c in cps
        ],
    )


def all_statuses(db: Session) -> list[schemas.PacketStatus]:
    ids = db.scalars(select(models.Packet.id).order_by(models.Packet.type, models.Packet.id))
    return [packet_status(db, pid) for pid in ids]


def handlers_for_packet(db: Session, packet_id: str) -> list[schemas.Handler]:
    """Contract (PLAN section 5): everyone who scanned this packet or its container."""
    packet = db.get(models.Packet, packet_id)
    if packet is None:
        raise LookupError(f"packet {packet_id} not found")
    ids = [packet_id] + ([packet.parent_id] if packet.parent_id else [])
    rows = db.execute(
        select(models.Scan, models.User, models.RouteCheckpoint.name)
        .join(models.User, models.User.id == models.Scan.user_id)
        .outerjoin(models.RouteCheckpoint, models.RouteCheckpoint.id == models.Scan.checkpoint_id)
        .where(models.Scan.packet_id.in_(ids), models.Scan.sig_valid.is_(True))
        .order_by(models.Scan.scanned_at)
    ).all()
    by_user: dict[str, dict[str, Any]] = {}
    for scan, user, cp_name in rows:
        h = by_user.setdefault(
            user.code,
            {
                "user_code": user.code,
                "role": user.role,
                "first_scan_at": scan.scanned_at,
                "last_scan_at": scan.scanned_at,
                "checkpoint_names": [],
            },
        )
        h["last_scan_at"] = scan.scanned_at
        if cp_name and cp_name not in h["checkpoint_names"]:
            h["checkpoint_names"].append(cp_name)
    return [schemas.Handler(**h) for h in by_user.values()]


def scan_schema(db: Session, s: models.Scan) -> schemas.Scan:
    cp = db.get(models.RouteCheckpoint, s.checkpoint_id) if s.checkpoint_id else None
    return schemas.Scan(
        id=str(s.id),
        checkpoint_name=cp.name if cp else None,
        user_code=_code(db, s.user_id),
        device_id=s.device_id,
        lat=s.lat,
        lng=s.lng,
        accuracy_m=s.accuracy_m,
        device_time=s.device_time,
        server_time=s.server_time,
        scanned_at=s.scanned_at,
        device_time_trusted=s.device_time_trusted,
        sig_valid=s.sig_valid,
        late_sync=s.late_sync,
        photo_url=f"/api/scans/{s.id}/photo" if s.photo_path else None,
    )


def packet_scans(db: Session, packet_id: str) -> list[schemas.Scan]:
    q = (
        select(models.Scan)
        .where(models.Scan.packet_id == packet_id)
        .order_by(models.Scan.scanned_at.desc())
    )
    return [scan_schema(db, s) for s in db.scalars(q)]


def recent_scans(db: Session, limit: int = 50) -> list[tuple[str | None, schemas.Scan]]:
    q = select(models.Scan).order_by(models.Scan.server_time.desc()).limit(limit)
    return [(s.packet_id, scan_schema(db, s)) for s in db.scalars(q)]


# --------------------------------------------------------------------------- writing


def _photo_ext(data: bytes) -> str:
    for magic, ext in PHOTO_MAGIC.items():
        if data.startswith(magic):
            if ext == "webp" and data[8:12] != b"WEBP":
                break
            return ext
    raise ValueError("seal photo must be a JPEG, PNG or WebP image")


def _save_photo(scan_id: uuid.UUID, data: bytes) -> str:
    if len(data) > MAX_PHOTO_BYTES:
        raise ValueError("seal photo is larger than 10 MB")
    ext = _photo_ext(data)
    folder = Path(settings.STORAGE_DIR) / "scans"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{scan_id}.{ext}"
    path.write_bytes(data)
    return str(path)


def _status_after(db: Session, cp: models.RouteCheckpoint) -> str:
    if cp.kind == "open":
        return "opened"
    site = db.get(models.Site, cp.site_id) if cp.site_id else None
    return "at_centre" if site is not None and site.kind == "centre" else "in_transit"


def scan_time(
    received: datetime, device_time: datetime, queued_offline: bool
) -> tuple[datetime, bool]:
    """When a scan happened, and whether the phone's time was believed.

    A live scan happened when the server received it. An offline-queued scan
    happened at the phone's time; phone clocks run on real time, so it is moved onto
    the demo clock (+ the current demo offset). It is believed only if it is not
    after the receive time (beyond a little clock drift, then clamped) and at most
    12 hours before it; otherwise the receive time is used and flagged.
    """
    received = clock.to_utc(received)
    if not queued_offline:
        return received, True
    moved = clock.to_utc(device_time) + clock.offset()
    if moved > received + DEVICE_CLOCK_SKEW or moved < received - OFFLINE_MAX_AGE:
        return received, False
    return min(moved, received), True


def record_scan(
    db: Session,
    user: models.User,
    qr_payload: str,
    lat: float,
    lng: float,
    accuracy_m: float,
    device_time: datetime,
    device_id: str,
    photo: bytes | None = None,
    queued_offline: bool = False,
    server_time: datetime | None = None,
    evaluate: bool = True,
) -> tuple[models.Scan, list[models.Alert]]:
    """Record one scan, update statuses, write `seals.scan`, then run the alert engine
    for this packet straight away (CLAUDE.md: alerts never wait for the next tick)."""
    from app.seals import alerts as engine

    at = server_time or clock.now()  # received at
    device_time = clock.to_utc(device_time)
    scanned_at, trusted = scan_time(at, device_time, queued_offline)
    packet_id = verify_qr(qr_payload)
    packet = db.get(models.Packet, packet_id) if packet_id else None
    sig_valid = packet is not None
    cp = next_checkpoint(db, packet, scanned_at, user.id) if packet else None
    # device clocks are real time; compare against real time, not the demo clock
    late = queued_offline and (clock.real_now() - device_time) > LATE_SYNC_AFTER

    scan = models.Scan(
        id=uuid.uuid4(),
        packet_id=packet.id if packet else None,
        checkpoint_id=cp.id if cp else None,
        user_id=user.id,
        device_id=device_id[:64],
        qr_payload=qr_payload[:160],
        lat=lat,
        lng=lng,
        accuracy_m=accuracy_m,
        device_time=device_time,
        server_time=at,
        scanned_at=scanned_at,
        device_time_trusted=trusted,
        sig_valid=sig_valid,
        late_sync=late,
        queued_offline=queued_offline,
    )
    if photo:
        scan.photo_path = _save_photo(scan.id, photo)
    db.add(scan)
    db.flush()

    if packet is not None and cp is not None:
        from app.seals.tracking import on_scan

        on_scan(db, user, packet, cp, scanned_at)
        new_status = _status_after(db, cp)
        packet.status = new_status
        if packet.type == "container":
            for child in db.scalars(
                select(models.Packet).where(models.Packet.parent_id == packet.id)
            ):
                if child.status in ("at_press", "in_transit"):
                    child.status = new_status

    ledger.append(
        db,
        user.id,
        "seals.scan",
        "packet",
        packet.id if packet else "unknown",
        {
            "scan_id": str(scan.id),
            "checkpoint_seq": cp.seq if cp else None,
            "sig_valid": sig_valid,
            "late_sync": late,
            "queued_offline": queued_offline,
            "device_time_trusted": trusted,
            "accuracy_m": round(accuracy_m, 1),
        },
    )

    raised: list[models.Alert] = []
    if not sig_valid:
        raised.append(
            engine.raise_alert(
                db,
                "invalid_signature",
                "red",
                f"A seal scanned by {user.code} failed signature verification. "
                "The QR may be forged or retyped.",
                dedupe_key=f"invalid:{scan.id}",
            )
        )
    elif evaluate:
        raised += engine.evaluate(db, [packet.id])  # type: ignore[union-attr]
    return scan, raised


def acknowledge(
    db: Session, alert_id: uuid.UUID, user: models.User, note: str | None
) -> models.Alert:
    alert = db.get(models.Alert, alert_id)
    if alert is None:
        raise LookupError("alert not found")
    if alert.acknowledged_at is None:
        alert.acknowledged_by = user.id
        alert.acknowledged_at = clock.now()
        alert.ack_note = note
        ledger.append(db, user.id, "seals.alert_ack", "alert", str(alert.id), {"kind": alert.kind})
    return alert


def list_alerts(
    db: Session,
    since: datetime | None = None,
    severity: str | None = None,
    packet_id: str | None = None,
    open_only: bool = False,
    limit: int = 200,
) -> list[models.Alert]:
    q = select(models.Alert).order_by(models.Alert.created_at.desc())
    if since:
        q = q.where(models.Alert.created_at >= since)
    if severity:
        q = q.where(models.Alert.severity == severity)
    if packet_id:
        q = q.where(models.Alert.packet_id == packet_id)
    if open_only:
        q = q.where(models.Alert.acknowledged_at.is_(None))
    return list(db.scalars(q.limit(limit)))


# --------------------------------------------------------------------------- labels


def labels_pdf(db: Session, paper_id: uuid.UUID | None = None) -> bytes:
    """A4 sheet of QR labels (3 x 7 per page) for every packet, to stick across seals."""
    import qrcode
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    q = select(models.Packet).order_by(models.Packet.type, models.Packet.id)
    if paper_id:
        q = q.where(models.Packet.paper_id == paper_id)
    packets = list(db.scalars(q))
    sites = {s.id: s.code for s in db.scalars(select(models.Site))}

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    pdf.setTitle("PaperTrail seal labels")
    w, h = A4
    cols, rows = 3, 7
    lw, lh = 63 * mm, 38 * mm
    x0, y0 = (w - cols * lw) / 2, h - 12 * mm - lh
    for i, p in enumerate(packets):
        if i and i % (cols * rows) == 0:
            pdf.showPage()
        slot = i % (cols * rows)
        x = x0 + (slot % cols) * lw
        y = y0 - (slot // cols) * lh
        pdf.setStrokeColorRGB(0.34, 0.28, 0.23)
        pdf.setDash(2, 2)
        pdf.rect(x + 1.5 * mm, y + 1.5 * mm, lw - 3 * mm, lh - 3 * mm)
        pdf.setDash()
        img = qrcode.make(p.qr_payload, box_size=6, border=1).get_image()
        side = lh - 8 * mm
        pdf.drawImage(ImageReader(img), x + 4 * mm, y + 4 * mm, side, side)
        tx = x + 6 * mm + side
        pdf.setFillColorRGB(0.16, 0.035, 0.027)
        pdf.setFont("Helvetica-Bold", 15)
        pdf.drawString(tx, y + lh - 12 * mm, p.id)
        pdf.setFont("Helvetica", 8)
        pdf.drawString(tx, y + lh - 17 * mm, p.type.capitalize())
        pdf.drawString(tx, y + lh - 21 * mm, f"Centre {sites.get(p.centre_site_id, '?')}")
        if p.parent_id:
            pdf.drawString(tx, y + lh - 25 * mm, f"In {p.parent_id}")
        pdf.setFont("Helvetica", 6.5)
        pdf.drawString(tx, y + 6 * mm, "Scan at every hand-off")
    pdf.showPage()
    pdf.save()
    return buf.getvalue()
