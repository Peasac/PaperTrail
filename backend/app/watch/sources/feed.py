"""Simulated public feed (data/feed/posts.json). Owner: P3.

A post becomes visible once the demo clock passes its time (minutes from the exam
start), so fast-forwarding the clock makes the centre-212 booklet photo appear.
Attachments are rendered from our own renderers and cached in STORAGE_DIR/feed.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import REPO_ROOT, settings
from app.db import models
from app.watch.sources.base import LeakItemIn

POSTS = REPO_ROOT / "data" / "feed" / "posts.json"


def posts() -> list[dict]:  # type: ignore[type-arg]
    data = json.loads(POSTS.read_text(encoding="utf-8"))
    return list(data["posts"])


def render(db: Session, att: dict) -> bytes:  # type: ignore[type-arg]
    cache = settings.STORAGE_DIR / "feed"
    cache.mkdir(parents=True, exist_ok=True)
    # renders depend on this database's codebook and booklets: key on them too
    book = db.scalar(select(models.CodebookEntry.id).order_by(models.CodebookEntry.id).limit(1))
    qr = db.scalar(select(models.Booklet.qr_payload).order_by(models.Booklet.id).limit(1))
    ident = hashlib.sha256(f"{book}|{qr}".encode()).hexdigest()[:10]
    parts = [str(att.get(k, "")) for k in ("render", "booklet_id", "user_code", "seed")]
    key = "-".join([*parts, ident])
    path = cache / f"{key}.jpg"
    if path.exists():
        return path.read_bytes()
    from app.redteam import service as rt
    from app.redteam.artifact import Artifact, handwriting
    from app.redteam.attacks.image import phone_photo
    from app.redteam.attacks.text import handwrite

    rng = random.Random(int(att.get("seed", 1)))
    kind = att["render"]
    if kind == "booklet_photo":
        base = rt.base_artifact(db, {"kind": "booklet", "booklet_id": int(att["booklet_id"])})
        data = phone_photo(base, rng).image
    elif kind == "handwrite":
        base = rt.base_artifact(db, {"kind": "insider_copy", "user_code": att["user_code"]})
        data = handwrite(base, rng).image
    elif kind == "guess_paper":
        from app.radar.match import public_corpus

        lines = public_corpus()
        rng.shuffle(lines)
        text = "GUESS PAPER 2026 - most expected\n" + "\n".join(
            f"{i + 1}. {t}" for i, t in enumerate(lines[:14])
        )
        data = phone_photo(Artifact("image", text, image=handwriting(text, rng)), rng).image
    else:
        raise ValueError(f"unknown render {kind}")
    assert data is not None
    path.write_bytes(data)
    return data


def fetch_since(db: Session, cursor: str | None) -> tuple[list[LeakItemIn], str | None]:
    exam = db.scalar(select(models.Exam).order_by(models.Exam.starts_at).limit(1))
    if exam is None:
        return [], cursor
    start = clock.to_utc(exam.starts_at)
    now = clock.to_utc(clock.now())
    seen = set((cursor or "").split(",")) - {""}
    out: list[LeakItemIn] = []
    for p in posts():
        at = start + timedelta(minutes=p["at_min"])
        if at > now or p["id"] in seen:
            continue
        data = render(db, p["attachment"]) if p.get("attachment") else None
        out.append(
            LeakItemIn("feed", f"{p['platform']}:{p['channel']}/{p['id']}", at, p["text"], data)
        )
        seen.add(p["id"])
    return out, ",".join(sorted(seen))
