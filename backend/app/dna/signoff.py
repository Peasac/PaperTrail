"""Expert sign-off on question versions (guide section 9). Owner: P2.

Every numeric question's 2-3 versions must be judged equal in difficulty by the
subject's moderator before the codebook may use them. Until then the question
counts as a single version (everyone sees version 1), so an unchecked version
never carries attribution weight. Moderators only review questions they have
already seen, so sign-off adds no exposure.
"""

from __future__ import annotations

import random
import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.db import models
from app.dna.content import open_row

PENDING_PER_MODERATOR = 4


def seed_signoffs(db: Session, seed: int = 42) -> dict[str, int]:
    """At seed time most versions are already signed off by their subject's moderator;
    a few questions in each moderator's own blocks stay pending for the demo."""
    from app.exposure.service import exposure_sets

    if db.scalar(select(models.Variant.id).where(models.Variant.approved_by.is_not(None)).limit(1)):
        return {"approved": 0, "pending": 0}
    rng = random.Random(seed)
    users = {u.code: u for u in db.scalars(select(models.User))}
    mods = {u.subject: u for u in users.values() if u.role == "moderator"}
    seen = exposure_sets(db)
    variants: dict[uuid.UUID, list[models.Variant]] = defaultdict(list)
    for v in db.scalars(select(models.Variant)):
        variants[v.question_id].append(v)
    qs = {
        q.id: q
        for q in db.scalars(select(models.Question).where(models.Question.id.in_(list(variants))))
    }
    pending: set[uuid.UUID] = set()
    for m in mods.values():
        own = sorted(
            (q for q in seen.get(m.code, set()) if q in variants and not qs[q].is_decoy), key=str
        )
        pending |= set(rng.sample(own, min(PENDING_PER_MODERATOR, len(own))))
    now = clock.now()
    approved = 0
    for qid, vs in variants.items():
        q = qs[qid]
        mod = mods.get(q.subject)
        if qid in pending or mod is None:
            continue
        for v in vs:
            v.approved_by, v.approved_at = mod.id, now
        approved += 1
    db.flush()
    ledger.append(
        db, None, "dna.signoff", "seed", "variants", {"approved": approved, "pending": len(pending)}
    )
    return {"approved": approved, "pending": len(pending)}


def queue(db: Session, user: models.User) -> list[dict[str, Any]]:
    """Version sets waiting for sign-off that this user may review."""
    from app.exposure.service import exposure_sets

    allowed = exposure_sets(db).get(user.code, set()) if user.role == "moderator" else None
    out = []
    rows: dict[uuid.UUID, list[models.Variant]] = defaultdict(list)
    for v in db.scalars(
        select(models.Variant)
        .where(models.Variant.approved_by.is_(None))
        .order_by(models.Variant.variant_index)
    ):
        rows[v.question_id].append(v)
    for qid, vs in rows.items():
        q = db.get(models.Question, qid)
        if q is None or q.is_decoy or (allowed is not None and qid not in allowed):
            continue
        notes = [
            a.note
            for a in db.scalars(
                select(models.Approval).where(
                    models.Approval.object_type == "variant",
                    models.Approval.object_id.like(f"{qid}%"),
                )
            )
            if a.note
        ]
        out.append(
            {
                "question_id": str(qid),
                "code": q.code,
                "subject": q.subject,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "versions": [
                    {
                        "variant_index": v.variant_index,
                        **{k: open_row(v)[k] for k in ("text", "options", "answer")},
                    }
                    for v in vs
                ],
                "notes": notes,
            }
        )
    return sorted(out, key=lambda r: r["code"])


def counts(db: Session) -> dict[str, int]:
    qs = {qid for qid in db.scalars(select(models.Variant.question_id))}
    pending = {
        qid
        for qid in db.scalars(
            select(models.Variant.question_id).where(models.Variant.approved_by.is_(None))
        )
    }
    return {"variant_questions": len(qs), "signed_off": len(qs - pending), "pending": len(pending)}


class SignoffError(Exception):
    pass


def decide(
    db: Session, user: models.User, question_id: uuid.UUID, decision: str, note: str | None
) -> dict[str, int]:
    from app.exposure.service import exposure_sets

    q = db.get(models.Question, question_id)
    if q is None:
        raise LookupError("no such question")
    vs = list(db.scalars(select(models.Variant).where(models.Variant.question_id == question_id)))
    if not vs:
        raise LookupError("this question has no versions")
    if user.role == "moderator":
        if user.subject != q.subject:
            raise SignoffError(f"{user.code} moderates {user.subject}, not {q.subject}.")
        if question_id not in exposure_sets(db).get(user.code, set()):
            raise SignoffError("Moderators sign off only questions they have already seen.")
    if all(v.approved_by for v in vs):
        raise SignoffError("Already signed off.")
    if decision == "revise" and not (note and note.strip()):
        raise SignoffError("Say what needs changing.")
    db.add(
        models.Approval(
            object_type="variant",
            object_id=f"{question_id}:{clock.iso(clock.now())}"[:64]
            if decision == "revise"
            else str(question_id),
            approver_id=user.id,
            decision="approve" if decision == "approve" else "reject",
            note=note,
            at=clock.now(),
        )
    )
    if decision == "approve":
        for v in vs:
            v.approved_by, v.approved_at = user.id, clock.now()
    db.flush()
    ledger.append(
        db,
        user.id,
        "dna.signoff",
        "question",
        str(question_id),
        {"decision": decision, "versions": len(vs)},
    )
    return counts(db)
