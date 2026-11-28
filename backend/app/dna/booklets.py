"""Candidate booklets. Owner: P2. Contracts from PLAN section 5.

Candidates never get different questions: booklets differ only in hidden ID
layers and set order (CLAUDE.md rule 6). Every booklet has a short number (like
a number plate), a signed QR and a set (A-D) whose question and option order is
fixed per set. Booklet 7731 sits in envelope E-4471 (centre C212, room 4, set C)
for the demo story.
"""

from __future__ import annotations

import random
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.schemas import Booklet
from app.core.security import sign_qr, verify_qr
from app.db import models
from app.dna import render, typography
from app.dna.content import open_row

SETS = ("A", "B", "C", "D")
PER_ENVELOPE = 30
STORY_BOOKLET = 7731
STORY_ENVELOPE = "E-4471"
STORY_SET = "C"
STORY_ROOM = "4"
SECTIONS = ("Physics", "Chemistry", "Biology")


def set_order(
    db: Session, paper: models.Paper, set_code: str
) -> list[tuple[models.Question, list[int]]]:
    """Questions in this set's order (sections kept), with the set's option order."""
    qs = list(
        db.scalars(
            select(models.Question).where(
                models.Question.id.in_([uuid.UUID(i) for i in paper.question_ids])
            )
        )
    )
    k = SETS.index(set_code)
    rng = random.Random(f"{paper.id}:{set_code}")
    out: list[tuple[models.Question, list[int]]] = []
    for sec in SECTIONS:
        part = sorted((q for q in qs if q.subject == sec), key=lambda q: q.code)
        if k:
            rng.shuffle(part)
        out += [(q, [(j + k) % 4 for j in range(4)]) for q in part]
    return out


def generate(
    db: Session, actor: models.User | None, paper_id: uuid.UUID, seed: int = 42
) -> dict[str, Any]:
    paper = db.get(models.Paper, paper_id)
    if paper is None:
        raise LookupError("no such paper")
    existing = list(
        db.scalars(
            select(models.Booklet.id)
            .where(models.Booklet.paper_id == paper.id)
            .order_by(models.Booklet.id)
        )
    )
    envelopes = list(
        db.scalars(
            select(models.Packet).where(models.Packet.type == "envelope").order_by(models.Packet.id)
        )
    )
    if not envelopes:
        raise LookupError("no envelopes; seed the physical chain first")
    if existing:
        return {
            "count": len(existing),
            "sets": list(SETS),
            "sample_booklet_ids": _samples(db, paper.id),
            "created": False,
        }
    rng = random.Random(seed)
    taken = set(db.scalars(select(models.Booklet.id)))
    pool = [i for i in range(1000, 10000) if i not in taken and i != STORY_BOOKLET]
    rng.shuffle(pool)
    story_free = STORY_BOOKLET not in taken
    by_centre: dict[uuid.UUID, list[models.Packet]] = {}
    for e in envelopes:
        by_centre.setdefault(e.centre_site_id, []).append(e)
    rooms: dict[str, str] = {}
    for envs in by_centre.values():
        nums = [str(k) for k in range(1, len(envs) + 1)]
        rng.shuffle(nums)
        for e, room in zip(envs, nums, strict=True):
            rooms[e.id] = room
        story = next((e for e in envs if e.id == STORY_ENVELOPE), None)
        if story is not None:  # put the story envelope in room 4
            other = next(e for e in envs if rooms[e.id] == STORY_ROOM)
            rooms[other.id], rooms[story.id] = rooms[story.id], STORY_ROOM
    now = clock.now()
    n = 0
    for e in envelopes:
        e.paper_id = paper.id
        for seat in range(PER_ENVELOPE):
            set_code = SETS[seat % 4]
            if e.id == STORY_ENVELOPE and seat == SETS.index(STORY_SET) and story_free:
                bid = STORY_BOOKLET
            else:
                bid = pool.pop()
            db.add(
                models.Booklet(
                    id=bid,
                    paper_id=paper.id,
                    set_code=set_code,
                    centre_site_id=e.centre_site_id,
                    room=rooms[e.id],
                    envelope_id=e.id,
                    printed_at=now,
                    qr_payload=sign_qr(str(bid)),
                )
            )
            n += 1
    db.flush()
    ledger.append(
        db,
        actor.id if actor else None,
        "dna.booklets",
        "paper",
        str(paper.id),
        {"count": n, "envelopes": len(envelopes), "sets": list(SETS), "seed": seed},
    )
    return {
        "count": n,
        "sets": list(SETS),
        "sample_booklet_ids": _samples(db, paper.id),
        "created": True,
    }


def _samples(db: Session, paper_id: uuid.UUID) -> list[int]:
    story = db.get(models.Booklet, STORY_BOOKLET)
    ids = [story.id] if story is not None and story.paper_id == paper_id else []
    for s in SETS:
        b = db.scalar(
            select(models.Booklet.id)
            .where(models.Booklet.paper_id == paper_id, models.Booklet.set_code == s)
            .order_by(models.Booklet.id)
            .limit(1)
        )
        if b is not None and b not in ids:
            ids.append(b)
    return ids


def lookup_booklet(db: Session, booklet_id: int) -> Booklet | None:
    b = db.get(models.Booklet, booklet_id)
    if b is None:
        return None
    site = db.get(models.Site, b.centre_site_id)
    return Booklet(
        booklet_id=b.id,
        paper_id=str(b.paper_id),
        set_code=b.set_code,
        centre_id=site.code if site else str(b.centre_site_id),
        centre_name=site.name if site else "",
        room=b.room,
        envelope_id=b.envelope_id,
        printed_at=b.printed_at,
    )


def verify(db: Session, qr_payload: str) -> int | None:
    bid = verify_qr(qr_payload.strip())
    if bid is None or not bid.isdigit():
        return None
    return int(bid) if db.get(models.Booklet, int(bid)) is not None else None


def booklet_pdf(db: Session, booklet_id: int) -> bytes:
    b = db.get(models.Booklet, booklet_id)
    if b is None:
        raise LookupError(f"no booklet {booklet_id}")
    paper = db.get(models.Paper, b.paper_id)
    exam = db.get(models.Exam, paper.exam_id) if paper else None
    site = db.get(models.Site, b.centre_site_id)
    assert paper is not None
    items = []
    for n, (q, perm) in enumerate(set_order(db, paper, b.set_code), start=1):
        c = open_row(q)
        items.append(render.Item(n, c["text"], [c["options"][i] for i in perm], q.subject))
    title = exam.name if exam else "Examination"
    meta = (
        f"Paper version {paper.version} · Set {b.set_code} · {len(items)} questions · 4 marks each"
    )
    # typography fingerprint: lay out once to see which options land on each page, then
    # indent every option line by the booklet's keyed +/- pattern (dna/typography.py)
    plain = render.story_pdf(render.items_html(title, meta, items), top=84)
    per_page = typography.options_per_page(plain)
    pdf = render.story_pdf(
        render.items_html(title, meta, items, typography.option_shifts(b.id, per_page)), top=84
    )
    return render.add_booklet_marks(
        pdf, b.id, b.set_code, b.qr_payload, site.code if site else "", b.room
    )


def render_booklet_page(db: Session, booklet_id: int, page: int = 1) -> bytes:
    """PNG of one booklet page (QR + set order), for LeakWatch feed images and Red Team."""
    return render.page_png(booklet_pdf(db, booklet_id), page)


def sample_pdf(db: Session, paper_id: uuid.UUID) -> bytes:
    ids = _samples(db, paper_id)
    if not ids:
        raise LookupError("no booklets for this paper")
    return render.merge([booklet_pdf(db, i) for i in ids])


def booklet_count(db: Session, paper_id: uuid.UUID) -> int:
    return int(
        db.scalar(select(func.count(models.Booklet.id)).where(models.Booklet.paper_id == paper_id))
        or 0
    )
