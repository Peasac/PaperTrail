"""PaperDNA codebook (guide 8.2). Owner: P2. Contracts from PLAN section 5.

Positions are every variant-able question (2 or 3 expert versions). Each insider
gets a random codeword over all positions; a codeword closer than `min_hamming`
to an existing one is redrawn. Every question an insider sees also gets its own
option order. Decoys come from the bank (two per insider, never on a paper).
"""

from __future__ import annotations

import random
import uuid
from collections import defaultdict

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import ledger
from app.db import models
from app.dna.content import open_row
from app.dna.schemas import VariantContent


def positions(db: Session) -> dict[uuid.UUID, int]:
    """question_id -> k for every real question whose versions are all signed off.
    A question still waiting for expert sign-off counts as one version."""
    rows = db.execute(
        select(
            models.Variant.question_id,
            func.count(models.Variant.id),
            func.count(models.Variant.approved_by),
        )
        .join(models.Question, models.Question.id == models.Variant.question_id)
        .where(models.Question.is_decoy.is_(False))
        .group_by(models.Variant.question_id)
    )
    return {qid: int(k) for qid, k, ok in rows if k > 1 and ok == k}


def hamming(a: dict[uuid.UUID, int], b: dict[uuid.UUID, int]) -> int:
    return sum(1 for q in a if a[q] != b.get(q))


def generate(
    db: Session,
    actor: models.User | None,
    seed: int = 42,
    min_hamming: int = 8,
    decoys_per_user: int = 2,
) -> dict[str, int]:
    from app.exposure.service import exposure_sets, insiders

    rng = random.Random(seed)
    pos = positions(db)
    order = sorted(pos, key=str)
    users = insiders(db)
    seen = exposure_sets(db)
    words: dict[str, dict[uuid.UUID, int]] = {}
    achieved = len(order)
    for u in users:
        for _ in range(1000):
            w = {q: rng.randrange(pos[q]) for q in order}
            dists = [hamming(w, other) for other in words.values()]
            if all(d >= min_hamming for d in dists):
                achieved = min([achieved, *dists])
                words[u.code] = w
                break
        else:
            raise RuntimeError(
                f"could not reach Hamming distance {min_hamming} with {len(order)} positions"
            )

    db.execute(delete(models.CodebookEntry))
    n = 0
    for u in users:
        w = words[u.code]
        qs = sorted(set(order) | seen.get(u.code, set()), key=str)
        for q in qs:
            perm = list(range(4))
            rng.shuffle(perm)
            db.add(
                models.CodebookEntry(
                    user_id=u.id, question_id=q, variant_index=w.get(q, 0), option_perm=perm
                )
            )
            n += 1
    db.flush()
    decoys = int(
        db.scalar(select(func.count(models.Question.id)).where(models.Question.is_decoy.is_(True)))
        or 0
    )
    out = {
        "users": len(users),
        "positions": len(order),
        "min_distance_achieved": achieved,
        "decoys_assigned": decoys,
        "entries": n,
    }
    ledger.append(
        db,
        actor.id if actor else None,
        "dna.codebook",
        "codebook",
        "current",
        {**out, "seed": seed, "min_hamming": min_hamming, "decoys_per_user": decoys_per_user},
    )
    return out


def codebook(db: Session) -> dict[str, dict[uuid.UUID, tuple[int, list[int]]]]:
    """user_code -> {question_id: (variant_index, option_perm)}."""
    codes = {u.id: u.code for u in db.scalars(select(models.User))}
    out: dict[str, dict[uuid.UUID, tuple[int, list[int]]]] = defaultdict(dict)
    for e in db.scalars(select(models.CodebookEntry)):
        out[codes[e.user_id]][e.question_id] = (e.variant_index, list(e.option_perm))
    return dict(out)


def variants_for(db: Session, question_id: uuid.UUID) -> list[VariantContent]:
    rows = list(
        db.scalars(
            select(models.Variant)
            .where(models.Variant.question_id == question_id)
            .order_by(models.Variant.variant_index)
        )
    )
    if not rows:
        q = db.get(models.Question, question_id)
        if q is None:
            raise LookupError(f"no question {question_id}")
        c = open_row(q)
        return [
            VariantContent(question_id=str(q.id), variant_index=0, sign_off_required=False, **c)
        ]
    return [
        VariantContent(
            question_id=str(question_id),
            variant_index=v.variant_index,
            sign_off_required=v.sign_off_required,
            **open_row(v),
        )
        for v in rows
    ]


def decoy_owner(db: Session, question_id: uuid.UUID) -> str | None:
    """user_code of the only insider who saw this decoy, or None if not a decoy."""
    q = db.get(models.Question, question_id)
    if q is None or not q.is_decoy or q.decoy_owner_user_id is None:
        return None
    u = db.get(models.User, q.decoy_owner_user_id)
    return u.code if u else None
