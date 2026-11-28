"""Expert sign-off on question versions (guide section 9). Owner: P2.

Every numeric question's 2-3 versions must be judged equal in difficulty before the
codebook may use them. The setter who wrote the question signs off its versions
(there is no separate moderator in this flow, and the setter has seen it anyway, so
sign-off adds no exposure). Until then the question counts as a single version
(everyone sees version 1), so an unchecked version never carries attribution weight.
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

PENDING_PER_SETTER = 1  # left waiting at seed time, so the queue has something to show


def seed_signoffs(db: Session, seed: int = 42) -> dict[str, int]:
    """At seed time most versions are already signed off by the setter who wrote them;
    one question per setter stays pending for the demo."""
    if db.scalar(select(models.Variant.id).where(models.Variant.approved_by.is_not(None)).limit(1)):
        return {"approved": 0, "pending": 0}
    rng = random.Random(seed)
    variants: dict[uuid.UUID, list[models.Variant]] = defaultdict(list)
    for v in db.scalars(select(models.Variant)):
        variants[v.question_id].append(v)
    qs = {
        q.id: q
        for q in db.scalars(select(models.Question).where(models.Question.id.in_(list(variants))))
    }
    by_setter: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for qid, q in qs.items():
        if q.created_by and not q.is_decoy:
            by_setter[q.created_by].append(qid)
    pending: set[uuid.UUID] = set()
    for own in by_setter.values():
        pending |= set(rng.sample(sorted(own, key=str), min(PENDING_PER_SETTER, len(own))))
    now = clock.now()
    approved = 0
    for qid, vs in variants.items():
        q = qs[qid]
        if qid in pending or q.created_by is None:
            continue
        for v in vs:
            v.approved_by, v.approved_at = q.created_by, now
        approved += 1
    db.flush()
    ledger.append(
        db, None, "dna.signoff", "seed", "variants", {"approved": approved, "pending": len(pending)}
    )
    return {"approved": approved, "pending": len(pending)}


def queue(db: Session, user: models.User) -> list[dict[str, Any]]:
    """Version sets waiting for sign-off that this user may review."""
    own_only = user.role == "setter"  # setters review the versions of what they wrote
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
        if q is None or q.is_decoy or (own_only and q.created_by != user.id):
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
    q = db.get(models.Question, question_id)
    if q is None:
        raise LookupError("no such question")
    vs = list(db.scalars(select(models.Variant).where(models.Variant.question_id == question_id)))
    if not vs:
        raise LookupError("this question has no versions")
    if user.role == "setter" and q.created_by != user.id:
        raise SignoffError("Setters sign off only the versions of questions they wrote.")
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
