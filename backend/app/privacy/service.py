"""Insider identities and name reveals. Owner: P1.

Dashboards show codes (T-07), never names. Seeing who is behind a code needs a
written reason from an investigator or HQ and the approval of two different
officials; one rejection closes the request. Every request, decision and view
of an identity is a ledger event. Identities are encrypted at rest.
"""

from __future__ import annotations

import json
import random
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.security import INSIDER_ROLES, decrypt_question, encrypt_question
from app.db import models
from app.privacy import schemas as ps

APPROVALS_NEEDED = 2
UNITS = ["Setting cell", "Moderation cell", "Translation cell", "Secure press", "Paper logistics"]
UNIT_FOR = {"setter": 0, "moderator": 1, "translator": 2, "printer": 3}


class RevealError(Exception):
    pass


def seed_identities(db: Session) -> int:
    """One synthetic identity record per insider (no real names: codes and staff ids only)."""
    have = set(db.scalars(select(models.Identity.user_id)))
    n = 0
    for u in db.scalars(
        select(models.User).where(models.User.role.in_(INSIDER_ROLES)).order_by(models.User.code)
    ):
        if u.id in have:
            continue
        rng = random.Random(u.code)
        record = {
            "staff_id": f"SR-{rng.randint(1000, 9999)}-{u.code.replace('-', '')}",
            "name": f"Staff member {u.code} (synthetic)",
            "unit": UNITS[UNIT_FOR.get(u.role, 4)],
            "engagement": rng.choice(
                ["Contract, this cycle", "Panel member since 2023", "Panel member since 2021"]
            ),
            "contact": "On file with HQ (not shown)",
        }
        ct, nonce, wk = encrypt_question(json.dumps(record).encode())
        db.add(models.Identity(user_id=u.id, ciphertext=ct, nonce=nonce, wrapped_key=wk))
        n += 1
    db.flush()
    return n


def _codes(db: Session) -> dict[uuid.UUID, str]:
    return {u.id: u.code for u in db.scalars(select(models.User))}


def schema(db: Session, r: models.NameReveal) -> ps.Reveal:
    codes = _codes(db)
    rows = db.scalars(
        select(models.Approval)
        .where(models.Approval.object_type == "name_reveal", models.Approval.object_id == str(r.id))
        .order_by(models.Approval.at)
    )
    return ps.Reveal(
        id=str(r.id),
        user_code=codes[r.target_user_id],
        reason=r.reason,
        leak_id=str(r.leak_id) if r.leak_id else None,
        requested_by=codes[r.requested_by],
        status=r.status,  # type: ignore[arg-type]
        status_label=ps.STATUS_LABELS[r.status],
        approvals=[
            ps.RevealDecision(
                approver_code=codes[a.approver_id], decision=a.decision, note=a.note, at=a.at
            )
            for a in rows
        ],  # type: ignore[arg-type]
        created_at=r.created_at,
        decided_at=r.decided_at,
    )


def request(
    db: Session, actor: models.User, user_code: str, reason: str, leak_id: uuid.UUID | None
) -> models.NameReveal:
    target = db.scalar(select(models.User).where(models.User.code == user_code))
    if target is None or target.role not in INSIDER_ROLES:
        raise LookupError(f"{user_code} is not an insider")
    if leak_id is not None and db.get(models.LeakItem, leak_id) is None:
        raise LookupError("no such leak")
    open_ = db.scalar(
        select(models.NameReveal).where(
            models.NameReveal.target_user_id == target.id, models.NameReveal.status == "pending"
        )
    )
    if open_ is not None:
        raise RevealError(f"A request for {user_code} is already waiting for officials.")
    r = models.NameReveal(
        target_user_id=target.id,
        leak_id=leak_id,
        reason=reason.strip(),
        requested_by=actor.id,
        status="pending",
        created_at=clock.now(),
    )
    db.add(r)
    db.flush()
    ledger.append(
        db,
        actor.id,
        "privacy.reveal_request",
        "name_reveal",
        str(r.id),
        {"target_user_id": str(target.id), "leak_id": str(leak_id) if leak_id else None},
    )
    return r


def decide(
    db: Session, actor: models.User, reveal_id: uuid.UUID, decision: str, note: str | None
) -> models.NameReveal:
    r = db.get(models.NameReveal, reveal_id)
    if r is None:
        raise LookupError("no such request")
    if r.status != "pending":
        raise RevealError(f"This request is already {r.status}.")
    if r.requested_by == actor.id:
        raise RevealError("The person who asked cannot approve their own request.")
    exists = db.scalar(
        select(models.Approval).where(
            models.Approval.object_type == "name_reveal",
            models.Approval.object_id == str(r.id),
            models.Approval.approver_id == actor.id,
        )
    )
    if exists:
        raise RevealError(f"{actor.code} has already decided; a second official must approve.")
    db.add(
        models.Approval(
            object_type="name_reveal",
            object_id=str(r.id),
            approver_id=actor.id,
            decision=decision,
            note=note,
            at=clock.now(),
        )
    )
    db.flush()
    ledger.append(
        db, actor.id, "privacy.reveal_decide", "name_reveal", str(r.id), {"decision": decision}
    )
    if decision == "reject":
        r.status, r.decided_at = "rejected", clock.now()
    else:
        yes = len(
            list(
                db.scalars(
                    select(models.Approval.id).where(
                        models.Approval.object_type == "name_reveal",
                        models.Approval.object_id == str(r.id),
                        models.Approval.decision == "approve",
                    )
                )
            )
        )
        if yes >= APPROVALS_NEEDED:
            r.status, r.decided_at = "approved", clock.now()
            ledger.append(
                db,
                actor.id,
                "privacy.reveal_granted",
                "name_reveal",
                str(r.id),
                {"target_user_id": str(r.target_user_id)},
            )
    return r


def identity(db: Session, actor: models.User, reveal_id: uuid.UUID) -> ps.IdentityOut:
    r = db.get(models.NameReveal, reveal_id)
    if r is None:
        raise LookupError("no such request")
    if r.status != "approved":
        raise RevealError("Two officials have not approved this request.")
    row = db.get(models.Identity, r.target_user_id)
    if row is None:
        raise LookupError("no identity on file")
    data = json.loads(decrypt_question(row.ciphertext, row.nonce, row.wrapped_key))
    ledger.append(
        db,
        actor.id,
        "privacy.reveal_view",
        "name_reveal",
        str(r.id),
        {"target_user_id": str(r.target_user_id)},
    )
    return ps.IdentityOut(user_code=_codes(db)[r.target_user_id], **data)


def list_reveals(db: Session) -> list[models.NameReveal]:
    return list(db.scalars(select(models.NameReveal).order_by(models.NameReveal.created_at.desc())))
