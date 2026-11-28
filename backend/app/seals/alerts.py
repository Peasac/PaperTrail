"""SealChain alerts. `raise_alert` is a cross-module contract (PLAN section 5):
P2 raises `rough_sheet_mismatch`, P3 raises `leak_match` through it.

The rule engine (`evaluate`) with all seven SealChain rules is at the bottom.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock, schemas
from app.core.clock import now, to_utc
from app.db import models

SEVERITIES = ("amber", "red")


def raise_alert(
    db: Session,
    kind: str,
    severity: str,
    message: str,
    packet_id: str | None = None,
    user_id: uuid.UUID | None = None,
    leak_id: uuid.UUID | None = None,
    dedupe_key: str | None = None,
) -> models.Alert:
    """Create an alert and write the `seals.alert` ledger event in the same transaction.

    `message` is plain language and never calls a person guilty. Pass a
    `dedupe_key` for alerts a periodic job might raise twice; an existing alert
    with the same key is returned instead of creating a new one.
    """
    if severity not in SEVERITIES:
        raise ValueError(f"severity must be one of {SEVERITIES}")
    if kind not in schemas.AlertKind.__args__:  # type: ignore[attr-defined]
        raise ValueError(f"unknown alert kind {kind!r}; add it to core/schemas.py and PLAN.md")
    if dedupe_key:
        existing = db.scalar(select(models.Alert).where(models.Alert.dedupe_key == dedupe_key))
        if existing:
            return existing
    alert = models.Alert(
        kind=kind,
        severity=severity,
        message=message,
        packet_id=packet_id,
        user_id=user_id,
        leak_id=leak_id,
        dedupe_key=dedupe_key,
        created_at=now(),
    )
    db.add(alert)
    db.flush()
    ledger.append(
        db,
        None,
        "seals.alert",
        "alert",
        str(alert.id),
        {
            "kind": kind,
            "severity": severity,
            "packet_id": packet_id,
            "user_id": str(user_id) if user_id else None,
            "leak_id": str(leak_id) if leak_id else None,
        },
    )
    if severity == "red":
        from app.ledger.holds import hold_for_alert

        hold_for_alert(db, alert)  # related records become "do not delete"
    return alert


def alert_schema(db: Session, alert: models.Alert) -> schemas.Alert:
    def code(uid: uuid.UUID | None) -> str | None:
        if uid is None:
            return None
        user = db.get(models.User, uid)
        return user.code if user else None

    return schemas.Alert(
        id=str(alert.id),
        kind=alert.kind,  # type: ignore[arg-type]
        severity=alert.severity,  # type: ignore[arg-type]
        severity_label=schemas.SEVERITY_LABELS[alert.severity],
        packet_id=alert.packet_id,
        user_code=code(alert.user_id),
        leak_id=str(alert.leak_id) if alert.leak_id else None,
        message=alert.message,
        created_at=alert.created_at,
        acknowledged_by=code(alert.acknowledged_by),
    )


def latest_alerts(db: Session, limit: int = 10) -> list[models.Alert]:
    q = select(models.Alert).order_by(models.Alert.created_at.desc()).limit(limit)
    return list(db.scalars(q))


# --------------------------------------------------------------------------- rule engine
#
# Runs right after every scan (service.record_scan), after every demo-clock change
# (POST /demo/clock) and every 30 s as a safety net (main.register_jobs).
# Each rule has a dedupe key, so running the engine again never repeats an alert.

OPENING_WARNING = timedelta(minutes=15)  # "exam starts within X minutes, no opening scan"
OPEN_GRACE = timedelta(minutes=2)  # time for the second official to scan after the first


def ist(dt: datetime) -> str:
    """Times inside alert messages are shown in IST, like the UI."""
    return (to_utc(dt) + timedelta(hours=5, minutes=30)).strftime("%H:%M IST")


def _raise_once(
    db: Session,
    out: list[models.Alert],
    key: str,
    kind: str,
    severity: str,
    message: str,
    packet_id: str | None,
) -> None:
    if db.scalar(select(models.Alert.id).where(models.Alert.dedupe_key == key)) is not None:
        return
    out.append(raise_alert(db, kind, severity, message, packet_id=packet_id, dedupe_key=key))


def _evaluate_packet(
    db: Session, packet: models.Packet, now: datetime, out: list[models.Alert]
) -> None:
    from app.seals import geo
    from app.seals.service import checkpoints_of, open_scans, scanned_seqs, valid_scans

    pid = packet.id
    cps = checkpoints_of(db, pid)
    by_id = {c.id: c for c in cps}
    done = scanned_seqs(db, packet)
    scans = valid_scans(db, pid)

    # left the press unsealed: scanned on the road before every booklet was packed in
    if packet.type == "envelope" and packet.packed_at is None and scans:
        from app.seals.packing import packed_ids, planned

        want = planned(db, pid)
        if want:
            have = len([b for b in want if b in packed_ids(db, pid)])
            _raise_once(
                db,
                out,
                f"unpacked:{pid}",
                "unpacked_dispatch",
                "red",
                f"{pid} was scanned on its route ({ist(scans[0].scanned_at)}) but was never "
                f"sealed at the press: {have} of {len(want)} booklets were scanned in.",
                pid,
            )

    # wrong place: further from the checkpoint than its radius plus GPS accuracy
    for s in scans:
        cp = by_id.get(s.checkpoint_id) if s.checkpoint_id else None
        if cp is None:
            continue
        inside, d = geo.within_geofence(s.lat, s.lng, s.accuracy_m, cp.lat, cp.lng, cp.radius_m)
        if not inside:
            _raise_once(
                db,
                out,
                f"wrong_place:{s.id}",
                "wrong_place",
                "red",
                f"{pid} was scanned {d:,.0f} m from '{cp.name}' "
                f"(allowed {cp.radius_m + s.accuracy_m:,.0f} m).",
                pid,
            )

    # duplicate QR: impossible speed between two scans, or a scan after the route ended
    for prev, cur in zip(scans, scans[1:], strict=False):
        d = geo.haversine_m(prev.lat, prev.lng, cur.lat, cur.lng)
        # when the scans happened, not when they reached us: two offline scans synced
        # together are not "5 km in 0 seconds"
        secs = (to_utc(cur.scanned_at) - to_utc(prev.scanned_at)).total_seconds()
        if d > 500 and geo.implied_speed_kmh(d, secs) > geo.MAX_SPEED_KMH:
            _raise_once(
                db,
                out,
                f"dup_speed:{cur.id}",
                "duplicate_qr",
                "red",
                f"{pid} was scanned {d / 1000:.1f} km apart within {max(secs, 0) / 60:.0f} min. "
                "Possible copied QR.",
                pid,
            )
    for s in scans:
        if s.checkpoint_id is None:
            after_open = bool(open_scans(db, packet))
            what = "after it was opened" if after_open else "after its route was complete"
            _raise_once(
                db,
                out,
                f"dup_after:{s.id}",
                "duplicate_qr",
                "red",
                f"{pid} was scanned again {what} ({ist(s.scanned_at)}). Possible copied QR.",
                pid,
            )

    for cp in cps:
        start, end = to_utc(cp.window_start), to_utc(cp.window_end)
        if cp.kind == "open":
            group = open_scans(db, packet)
            if group:
                first = to_utc(group[0].scanned_at)
                if first < start:
                    mins = round((start - first).total_seconds() / 60)
                    _raise_once(
                        db,
                        out,
                        f"opened_early:{pid}",
                        "opened_early",
                        "red",
                        f"{pid} was opened {mins} min before its window ({ist(start)}).",
                        pid,
                    )
                scanners = {s.user_id for s in group}
                if len(scanners) < cp.required_scanners and now - first >= OPEN_GRACE:
                    _raise_once(
                        db,
                        out,
                        f"single_official:{pid}",
                        "single_official",
                        "red",
                        f"{pid} was opened by {len(scanners)} of {cp.required_scanners} "
                        "required officials.",
                        pid,
                    )
            elif now >= end - OPENING_WARNING:
                _raise_once(
                    db,
                    out,
                    f"not_opened:{pid}",
                    "opening_not_scanned",
                    "red",
                    f"The exam starts at {ist(end)} and {pid} has no opening scan. "
                    "Possible tampering: check the packet now.",
                    pid,
                )
            continue

        if cp.seq in done or now <= end:
            continue
        # an envelope still inside a container that missed the same checkpoint:
        # the container's alert already covers it
        if packet.parent_id:
            parent = db.get(models.Packet, packet.parent_id)
            if parent is not None:
                parent_cps = {c.seq for c in checkpoints_of(db, parent.id)}
                if cp.seq in parent_cps and cp.seq not in scanned_seqs(db, parent):
                    continue
        _raise_once(
            db,
            out,
            f"missed:{pid}:{cp.seq}",
            "missed_scan",
            "amber",
            f"{pid} has no '{cp.name}' scan (window closed {ist(end)}). Unverified: check now.",
            pid,
        )


def evaluate(db: Session, packet_ids: list[str] | None = None) -> list[models.Alert]:
    """Run every rule; return the alerts raised by this run (not earlier ones)."""
    now = clock.now()
    q = select(models.Packet).order_by(models.Packet.id)
    if packet_ids is not None:
        q = q.where(models.Packet.id.in_(packet_ids))
    out: list[models.Alert] = []
    for packet in db.scalars(q).all():
        _evaluate_packet(db, packet, now, out)
    from app.seals.tracking import evaluate_trips

    evaluate_trips(db, _raise_once, out, packet_ids, now)
    return out
