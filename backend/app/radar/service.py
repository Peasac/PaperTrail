"""LeakRadar service (module 5). Owner: P3. Contracts from PLAN section 5.

ingest -> process_leak: decode (QR), OCR, split, match against every question,
version and decoy, read which version and option order each match shows, score
guessability against the public corpus, give a verdict, then rank leads.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.config import settings
from app.db import models
from app.radar import preprocess
from app.radar.match import Match, matcher_for
from app.radar.schemas import VERDICT_TEXT, Decoded, Leak, LeakMatchOut, LeakSummary, VerdictBrief
from app.radar.split import split_questions

LEAK_DIR = "leaks"
DUP_PHASH = 6  # bits


class Duplicate(Exception):
    def __init__(self, leak_id: uuid.UUID) -> None:
        self.leak_id = leak_id


def _dir() -> Path:
    d = settings.STORAGE_DIR / LEAK_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def ingest(db: Session, source: str, data: bytes | str, source_ref: str | None) -> uuid.UUID:
    """Store a leak (file bytes or text), its SHA-256 and perceptual hash; return leak_id."""
    raw = data.encode() if isinstance(data, str) else data
    sha = hashlib.sha256(raw).hexdigest()
    ph = None
    path = None
    text = None
    if isinstance(data, str):
        text = data
    else:
        kind = preprocess.kind_of(data)
        if kind == "unknown":
            raise ValueError("Only JPEG, PNG, WebP or PDF files are accepted")
        ext = {"jpeg": "jpg"}.get(kind, kind)
        p = _dir() / f"{sha}.{ext}"
        if not p.exists():
            p.write_bytes(data)
        path = str(p.relative_to(settings.STORAGE_DIR))
        if kind != "pdf":
            ph = preprocess.phash(preprocess.load(data))
    dup = _find_duplicate(db, sha, ph)
    leak = models.LeakItem(
        source=source,
        source_ref=source_ref,
        file_path=path,
        text_input=text,
        sha256=sha,
        phash=ph,
        status="processing",
        duplicate_of=dup,
        decoded={},
        first_seen_at=clock.now(),
    )
    db.add(leak)
    db.flush()
    ledger.append(
        db,
        None,
        "radar.ingest",
        "leak_item",
        str(leak.id),
        {"source": source, "sha256": sha, "phash": ph, "duplicate_of": str(dup) if dup else None},
    )
    return leak.id


def _find_duplicate(db: Session, sha: str, ph: str | None) -> uuid.UUID | None:
    same = db.scalar(
        select(models.LeakItem.id)
        .where(models.LeakItem.sha256 == sha)
        .order_by(models.LeakItem.first_seen_at)
        .limit(1)
    )
    if same:
        return same
    if ph:
        for lid, other in db.execute(
            select(models.LeakItem.id, models.LeakItem.phash).where(
                models.LeakItem.phash.is_not(None)
            )
        ):
            if preprocess.phash_distance(ph, other) <= DUP_PHASH:
                return lid
    return None


def _read(leak: models.LeakItem) -> tuple[str, list[Any]]:
    """(text, images) of the leak."""
    if leak.text_input is not None:
        return leak.text_input, []
    assert leak.file_path
    data = (settings.STORAGE_DIR / leak.file_path).read_bytes()
    if preprocess.kind_of(data) == "pdf":
        text, imgs = preprocess.pdf_pages(data)
        return text, imgs
    return "", [preprocess.load(data)]


def analyse(
    db: Session, text: str, imgs: list[Any]
) -> tuple[str, dict[str, Any], list[Match], Any]:
    """Decode, OCR, split and match without writing anything (Red Team uses it directly)."""
    from app.dna.booklets import verify

    decoded: dict[str, Any] = {}
    payloads = [p for img in imgs for p in preprocess.decode_qr(img)]
    if payloads:
        ids = [verify(db, p) for p in payloads]
        good = [i for i in ids if i is not None]
        decoded["qr_valid"] = bool(good)
        decoded["booklet_id"] = good[0] if good else None
    if imgs:
        # second, independent booklet ID: the keyed typography pattern (dna/typography.py);
        # it names the booklet when the QR is cropped, covered or retyped
        from app.radar import typography

        booklets = [int(i) for i in db.scalars(select(models.Booklet.id))]
        for img in imgs:
            t = typography.decode(img, booklets)
            if t is not None:
                decoded["typography"] = t
                if decoded.get("booklet_id") is None:
                    decoded["booklet_id"] = t["booklet_id"]
                    decoded["booklet_source"] = "typography"
                break
    if imgs and not text.strip():
        from app.radar import ocr

        text = "\n".join(ocr.read(preprocess.clean(img)) for img in imgs)
        decoded["ocr_engine"] = ocr.engine_name()
    m = matcher_for(db)
    qs = split_questions(text)
    matches = m.match(qs)
    decoded["engine"] = m.engine
    decoded["leak_questions"] = len(qs)
    return text, decoded, matches, m


def process_leak(db: Session, leak_id: uuid.UUID) -> Leak:
    """OCR, split, match, variants, guessability, verdict. Used by LeakWatch and Red Team."""
    from app.attribution.service import attribute
    from app.dna.booklets import lookup_booklet

    leak = db.get(models.LeakItem, leak_id)
    if leak is None:
        raise LookupError(f"no leak {leak_id}")
    savepoint = db.begin_nested()  # a failure undoes only this leak's processing
    try:
        text, imgs = _read(leak)
        text, decoded, matches, m = analyse(db, text, imgs)
        keep = {k: v for k, v in (leak.decoded or {}).items() if k in ("posted_at", "post_text")}
        decoded = {**keep, **decoded}
        leak.ocr_text = text
        booklet_id = decoded.get("booklet_id")
        if booklet_id is not None:
            leak.booklet_id = int(booklet_id)
            b = lookup_booklet(db, int(booklet_id))
            decoded["order_set"] = _order_set(db, int(booklet_id), matches) if b else None
        db.execute(delete(models.LeakMatch).where(models.LeakMatch.leak_item_id == leak.id))
        for x in matches:
            db.add(
                models.LeakMatch(
                    leak_item_id=leak.id,
                    leak_q_index=x.leak_q_index,
                    leak_text=x.leak_text,
                    question_id=uuid.UUID(x.question_id),
                    variant_index=x.variant_index,
                    option_perm=x.option_perm,
                    similarity=x.similarity,
                    guessability=x.guessability,
                    is_decoy_hit=x.is_decoy_hit,
                    lang=x.lang,
                )
            )
        from app.radar.verdict import verdict

        label, reason = verdict(
            matches,
            m.th,
            bool(decoded.get("qr_valid")),
            typography=decoded.get("typography") is not None,
        )
        leak.verdict, leak.verdict_reason = label, reason
        decoded["processed_at"] = clock.iso(clock.now())
        leak.decoded = decoded
        leak.status = "done"
        db.flush()
        ledger.append(
            db,
            None,
            "radar.match",
            "leak_item",
            str(leak.id),
            {
                "matched": len(matches),
                "decoy_hits": sum(x.is_decoy_hit for x in matches),
                "booklet_id": booklet_id,
                "engine": m.engine,
            },
        )
        ledger.append(db, None, "radar.verdict", "leak_item", str(leak.id), {"verdict": label})
        att = attribute(db, leak.id)
        if label == "real" and leak.source != "redteam":
            _alert(db, leak, matches, att.status)
        savepoint.commit()
    except Exception as exc:  # a broken file must not take the worker down
        savepoint.rollback()
        leak = db.get(models.LeakItem, leak_id)
        assert leak is not None
        leak.status = "failed"
        leak.error = f"{type(exc).__name__}: {exc}"[:500]
        db.flush()
    return leak_schema(db, leak)


def _order_set(db: Session, booklet_id: int, matches: list[Match]) -> str | None:
    """Which set's question order the leaked page follows (a second ID layer)."""
    from app.dna.booklets import SETS, set_order

    b = db.get(models.Booklet, booklet_id)
    paper = db.get(models.Paper, b.paper_id) if b else None
    if paper is None or len(matches) < 2:
        return None
    seen = [x.question_id for x in sorted(matches, key=lambda x: x.leak_q_index)]
    for s in SETS:
        order = [str(q.id) for q, _ in set_order(db, paper, s)]
        pos = [order.index(q) for q in seen if q in order]
        if len(pos) >= 2 and pos == sorted(pos):
            return s
    return None


def _alert(db: Session, leak: models.LeakItem, matches: list[Match], status: str) -> None:
    from app.seals.alerts import raise_alert

    bits = [f"Real match, {len(matches)} questions" if matches else "Real match"]
    if leak.booklet_id:
        b = db.get(models.Booklet, leak.booklet_id)
        site = db.get(models.Site, b.centre_site_id) if b else None
        if b:
            bits.append(
                f"booklet {b.id}, set {b.set_code}, {site.code if site else ''} room {b.room}"
            )
    posted = (leak.decoded or {}).get("posted_at")
    seen = _parse(posted) if posted else leak.first_seen_at
    when = (clock.to_utc(seen) + timedelta(hours=5, minutes=30)).strftime("%H:%M")
    bits.append(
        f"first seen {when} on {leak.source}{' ' + leak.source_ref if leak.source_ref else ''}"
    )
    if status == "lead":
        bits.append("a lead needs second evidence")
    raise_alert(
        db,
        "leak_match",
        "red",
        ", ".join(bits) + ".",
        packet_id=None,
        leak_id=leak.id,
        dedupe_key=f"leak:{leak.sha256}",
    )


# --------------------------------------------------------------------------- read side


def summary_schema(db: Session, leak: models.LeakItem) -> LeakSummary:
    n = len(
        list(
            db.scalars(select(models.LeakMatch.id).where(models.LeakMatch.leak_item_id == leak.id))
        )
    )
    return LeakSummary(
        leak_id=str(leak.id),
        source=leak.source,
        source_ref=leak.source_ref,
        first_seen_at=leak.first_seen_at,
        status=leak.status,  # type: ignore[arg-type]
        verdict=VerdictBrief(label=leak.verdict, label_text=VERDICT_TEXT[leak.verdict])
        if leak.verdict
        else None,  # type: ignore[arg-type]
        matched_count=n,
        posted_at=_parse(leak.decoded["posted_at"])
        if (leak.decoded or {}).get("posted_at")
        else None,
        post_text=(leak.decoded or {}).get("post_text"),
    )


def leak_schema(db: Session, leak: models.LeakItem) -> Leak:
    from app.dna.booklets import lookup_booklet
    from app.radar.schemas import Verdict

    qrows = list(db.scalars(select(models.Question)))
    fam = {q.id: q.family_id for q in qrows}
    qcode = {q.id: q.code for q in qrows}
    rows = list(
        db.scalars(
            select(models.LeakMatch)
            .where(models.LeakMatch.leak_item_id == leak.id)
            .order_by(models.LeakMatch.leak_q_index)
        )
    )
    base = summary_schema(db, leak)
    d = leak.decoded or {}
    out = Leak(
        **base.model_dump(exclude={"verdict"}),
        sha256=leak.sha256,
        phash=leak.phash,
        file_url=f"/api/leaks/{leak.id}/file" if leak.file_path else None,
        ocr_text=leak.ocr_text,
        error=leak.error,
        leak_questions=d.get("leak_questions"),
        engine=d.get("engine"),
        order_set=d.get("order_set"),
        decoded=Decoded(
            qr_valid=d.get("qr_valid"),
            booklet_id=d.get("booklet_id"),
            booklet_source=d.get("booklet_source") or ("qr" if d.get("qr_valid") else None),
            typography_booklet_id=(d.get("typography") or {}).get("booklet_id"),
            trustmark_payload=d.get("trustmark_payload"),
        ),
        booklet=lookup_booklet(db, leak.booklet_id) if leak.booklet_id else None,
        matches=[
            LeakMatchOut(
                leak_q_index=r.leak_q_index,
                leak_text=r.leak_text,
                question_id=str(r.question_id),
                question_code=qcode.get(r.question_id),
                family_id=fam.get(r.question_id, ""),
                variant_index=r.variant_index,
                option_perm=r.option_perm,
                similarity=r.similarity,
                guessability=r.guessability,
                is_decoy_hit=r.is_decoy_hit,
                lang=r.lang,
            )
            for r in rows
        ],
    )
    out.verdict = (
        Verdict(
            label=leak.verdict,
            label_text=VERDICT_TEXT[leak.verdict],
            reason=leak.verdict_reason or "",
        )
        if leak.verdict
        else None
    )  # type: ignore[arg-type]
    return out


def list_leaks(
    db: Session, limit: int = 50, since: Any = None, include_redteam: bool = False
) -> list[models.LeakItem]:
    q = select(models.LeakItem).order_by(models.LeakItem.first_seen_at.desc()).limit(limit)
    if not include_redteam:
        q = q.where(models.LeakItem.source != "redteam")
    if since is not None:
        q = q.where(models.LeakItem.first_seen_at > since)
    return list(db.scalars(q))


def leak_clock(db: Session) -> dict[str, Any]:
    """{first_seen_at, first_lead_at} for the Command Centre Leak Clock."""
    real = list(
        db.scalars(
            select(models.LeakItem)
            .where(models.LeakItem.verdict == "real", models.LeakItem.source != "redteam")
            .order_by(models.LeakItem.first_seen_at)
        )
    )
    if not real:
        return {"first_seen_at": None, "first_lead_at": None}
    leads = set(
        db.scalars(
            select(models.AttributionRow.leak_item_id).where(models.AttributionRow.status == "lead")
        )
    )
    lead_times = [
        clock.to_utc(_parse(x.decoded["processed_at"]))
        for x in real
        if (x.id in leads or x.booklet_id) and (x.decoded or {}).get("processed_at")
    ]
    return {
        "first_seen_at": real[0].first_seen_at,
        "first_lead_at": min(lead_times) if lead_times else None,
    }


def _parse(iso: str) -> Any:
    from datetime import datetime

    return datetime.fromisoformat(iso.replace("Z", "+00:00"))
