"""Insider copies. Owner: P2. Contract from PLAN section 5.

An insider's copy holds every question they work on, each in their own version
(codeword) and option order, with their two decoys mixed in. Nothing in the copy
says which items are decoys or which version this is.
"""

from __future__ import annotations

import hashlib
import random
import uuid
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.db import models
from app.dna import render
from app.dna.content import open_row, permute

IST = timedelta(hours=5, minutes=30)


def _user(db: Session, user_code: str) -> models.User:
    u = db.scalar(select(models.User).where(models.User.code == user_code))
    if u is None:
        raise LookupError(f"no user {user_code}")
    return u


def latest_session(db: Session, user: models.User) -> models.AccessSession | None:
    return db.scalar(
        select(models.AccessSession)
        .where(models.AccessSession.user_id == user.id)
        .order_by(models.AccessSession.started_at.desc())
        .limit(1)
    )


def overlay_text(user: models.User, session: models.AccessSession | None) -> str:
    ref = session.token[:8] if session else "no-session"
    stamp = (clock.to_utc(clock.now()) + IST).strftime("%d %b %Y %H:%M IST")
    return f"{user.code} · {user.display_name} · session {ref} · {stamp}"


def copy_items(
    db: Session, user: models.User, only: set[uuid.UUID] | None = None, lang: str = "en"
) -> list[dict[str, Any]]:
    """The insider's questions in their version and option order, decoys mixed in.
    lang="hi" uses the Hindi version where one exists (translators' blocks)."""
    from app.exposure.service import exposure_sets

    seen = exposure_sets(db).get(user.code, set())
    if only is not None:
        seen &= only | set(
            db.scalars(
                select(models.Question.id).where(models.Question.decoy_owner_user_id == user.id)
            )
        )
    qs = list(db.scalars(select(models.Question).where(models.Question.id.in_(seen))))
    real = sorted((q for q in qs if not q.is_decoy), key=lambda q: (q.block_id or "", q.code))
    decoys = sorted((q for q in qs if q.is_decoy), key=lambda q: q.code)
    rng = random.Random(int(hashlib.sha256(user.code.encode()).hexdigest()[:8], 16))
    ordered = list(real)
    for d in decoys:  # a decoy sits among the real items, never first or last
        ordered.insert(rng.randint(1, max(1, len(ordered) - 1)), d)
    book = {
        e.question_id: e
        for e in db.scalars(
            select(models.CodebookEntry).where(models.CodebookEntry.user_id == user.id)
        )
    }
    variants: dict[tuple[uuid.UUID, int], models.Variant] = {
        (v.question_id, v.variant_index): v
        for v in db.scalars(
            select(models.Variant).where(models.Variant.question_id.in_([q.id for q in ordered]))
        )
    }
    hindi: dict[tuple[uuid.UUID, int], models.Translation] = {}
    if lang != "en":
        hindi = {
            (t.question_id, t.variant_index): t
            for t in db.scalars(
                select(models.Translation).where(
                    models.Translation.lang == lang,
                    models.Translation.question_id.in_([q.id for q in ordered]),
                )
            )
        }
    out = []
    block = ordered[0].block_id if ordered else None
    for n, q in enumerate(ordered, start=1):
        block = q.block_id or block  # a decoy carries its neighbour's block label
        e = book.get(q.id)
        vi = e.variant_index if e else 0
        row = variants.get((q.id, vi)) if vi else None
        c = open_row(row) if row is not None else open_row(q)
        tr = hindi.get((q.id, vi))
        if tr is not None:
            c = {**c, **{k: v for k, v in open_row(tr).items() if k in ("text", "options")}}
        perm = list(e.option_perm) if e else list(range(len(c["options"])))
        opts, ans = permute(c["options"], c["answer"], perm)
        out.append(
            {
                "question_id": str(q.id),
                "number": n,
                "text": c["text"],
                "options": opts,
                "subject": q.subject,
                "code": q.code,
                "block_id": block,
                "topic": q.topic,
                "_answer": ans,
            }
        )
    return out


def copy_view(db: Session, user_code: str) -> dict[str, Any]:
    user = _user(db, user_code)
    sess = latest_session(db, user)
    return {
        "user_code": user.code,
        "session_token": sess.token if sess else "",
        "overlay_text": overlay_text(user, sess),
        "questions": [
            {k: it[k] for k in ("question_id", "number", "text", "options")}
            for it in copy_items(db, user)
        ],
    }


def render_copy(
    db: Session, user_code: str, fmt: Literal["text", "png", "pdf"], lang: str = "en"
) -> bytes | str:
    """The insider's own copy (their codeword of variants plus decoys). Used by the Red Team."""
    user = _user(db, user_code)
    items = copy_items(db, user, lang=lang)
    if fmt == "text":
        lines = []
        for it in items:
            lines.append(f"{it['number']}. {it['text']}")
            lines += [f"   ({render.LETTERS[k]}) {o}" for k, o in enumerate(it["options"])]
        return "\n".join(lines) + "\n"
    sess = latest_session(db, user)
    body = render.items_html(
        f"Working copy · {user.code}",
        f"Restricted. Every copy is unique to its holder. {len(items)} items.",
        [render.Item(it["number"], it["text"], it["options"], it["subject"]) for it in items],
    )
    pdf = render.add_overlay(render.story_pdf(body), overlay_text(user, sess))
    if fmt == "pdf":
        return pdf
    if fmt == "png":
        return render.page_png(pdf, 1)
    raise ValueError("fmt must be text, png or pdf")
