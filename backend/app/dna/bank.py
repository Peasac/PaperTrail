"""Question bank access. Owner: P2. Contract from PLAN section 5."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.dna.content import open_row
from app.dna.schemas import MatchTarget


def match_corpus(db: Session) -> list[MatchTarget]:
    """Every real question, every variant and every decoy as decrypted plain text."""
    variants: dict[object, list[models.Variant]] = {}
    for v in db.scalars(select(models.Variant).order_by(models.Variant.variant_index)):
        variants.setdefault(v.question_id, []).append(v)
    out: list[MatchTarget] = []
    for q in db.scalars(select(models.Question).order_by(models.Question.code)):
        vs = variants.get(q.id)
        if vs:
            for v in vs:
                c = open_row(v)
                out.append(
                    MatchTarget(
                        question_id=str(q.id),
                        family_id=q.family_id,
                        variant_index=v.variant_index,
                        text=c["text"],
                        options=c["options"],
                        numbers=c["numbers"],
                        is_decoy=q.is_decoy,
                    )
                )
        else:
            c = open_row(q)
            out.append(
                MatchTarget(
                    question_id=str(q.id),
                    family_id=q.family_id,
                    variant_index=None,
                    text=c["text"],
                    options=c["options"],
                    numbers=c["numbers"],
                    is_decoy=q.is_decoy,
                )
            )
    # Hindi versions: same question, same version index, own wording
    by_id = {str(q.id): q for q in db.scalars(select(models.Question))}
    multi = {str(k) for k in variants}
    for t in db.scalars(select(models.Translation).order_by(models.Translation.variant_index)):
        q = by_id[str(t.question_id)]
        c = open_row(t)
        out.append(
            MatchTarget(
                question_id=str(q.id),
                family_id=q.family_id,
                variant_index=t.variant_index if str(q.id) in multi else None,
                text=c["text"],
                options=c["options"],
                numbers=c["numbers"],
                is_decoy=q.is_decoy,
                lang=t.lang,
            )
        )
    return out
