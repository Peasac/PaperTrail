"""SealChain alerts. `raise_alert` is a cross-module contract (PLAN section 5):
P2 raises `rough_sheet_mismatch`, P3 raises `leak_match` through it.

The rule engine (missed scan, opened early, wrong place, ...) lands in the
SealChain PR; it will live in this file next to `raise_alert`.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import schemas
from app.core.clock import now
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
