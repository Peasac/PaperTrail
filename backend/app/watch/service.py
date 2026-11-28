"""LeakWatch jobs (module 10). Owner: P3.

Pipeline per item: keyword filter, dedupe (SHA-256 and perceptual hash, inside
ingest), LeakRadar, attribution, HQ alert on a real match.
"""

from __future__ import annotations

import secrets
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.config import settings
from app.db import models
from app.watch.sources import feed, telegram
from app.watch.sources.base import LeakItemIn, interesting

SOURCES = ("feed", "telegram", "tipline")


def _src(db: Session, name: str) -> models.WatchSource:
    row = db.get(models.WatchSource, name)
    if row is None:
        row = models.WatchSource(name=name, ok=True)
        db.add(row)
        db.flush()
    return row


def run(db: Session, actor_id: Any, sources: list[str] | None = None) -> dict[str, Any]:
    from app.radar.service import ingest, process_leak

    sources = sources or ["feed", "telegram"]
    fetched = 0
    leak_ids: list[str] = []
    errors: list[dict[str, str]] = []
    for name in sources:
        row = _src(db, name)
        row.last_run_at = clock.now()
        if name == "tipline":
            row.ok, row.last_error = True, None  # tips are processed as they arrive
            continue
        try:
            fetch = feed.fetch_since if name == "feed" else telegram.fetch_since
            items, cursor = fetch(db, row.cursor)
        except telegram.NotConfigured as exc:
            row.ok, row.last_error = False, str(exc)
            errors.append({"source": name, "message": str(exc)})
            continue
        except Exception as exc:  # one source failing must not stop the others
            row.ok, row.last_error = False, f"{type(exc).__name__}: {exc}"[:300]
            errors.append({"source": name, "message": row.last_error})
            continue
        row.cursor, row.ok, row.last_error = cursor, True, None
        fetched += len(items)
        for it in items:
            if not interesting(it.text, it.data is not None):
                continue
            leak_ids.append(str(_take(db, it, ingest, process_leak)))
    out = {"fetched": fetched, "new_items": len(leak_ids), "leak_ids": leak_ids, "errors": errors}
    ledger.append(
        db,
        actor_id,
        "watch.run",
        "watch",
        ",".join(sources),
        {k: v for k, v in out.items() if k != "leak_ids"},
    )
    return out


def _take(db: Session, it: LeakItemIn, ingest: Any, process_leak: Any) -> Any:
    lid = ingest(db, it.source, it.data if it.data is not None else it.text, it.source_ref)
    leak = db.get(models.LeakItem, lid)
    assert leak is not None
    # first_seen_at stays when we saw it (the Leak Clock); keep when it was posted too
    leak.decoded = {"posted_at": clock.iso(it.posted_at), "post_text": it.text[:280]}
    db.flush()
    process_leak(db, lid)
    return lid


def status(db: Session) -> dict[str, Any]:
    rows = {r.name: r for r in db.scalars(select(models.WatchSource))}
    last = max(
        (r.last_run_at for r in rows.values() if r.last_run_at), default=None, key=clock.to_utc
    )
    return {
        "interval_minutes": settings.watch_interval_minutes,
        "exam_day_mode": settings.EXAM_DAY_MODE,
        "last_run_at": last,
        "sources": [
            {
                "name": n,
                "ok": rows[n].ok if n in rows else (n != "telegram" or telegram.configured()),
                "cursor": rows[n].cursor if n in rows else None,
                "last_error": rows[n].last_error
                if n in rows
                else (None if n != "telegram" or telegram.configured() else "Not configured"),
            }
            for n in SOURCES
        ],
    }


def tip(db: Session, data: bytes, note: str | None) -> tuple[str, Any]:
    from app.radar.service import ingest

    lid = ingest(db, "tipline", data, None)
    receipt = secrets.token_hex(4).upper()
    db.add(models.Tip(receipt_id=receipt, leak_item_id=lid, note=note, received_at=clock.now()))
    leak = db.get(models.LeakItem, lid)
    if leak is not None:
        leak.source_ref = f"tip {receipt}"
    db.flush()
    ledger.append(db, None, "watch.tip", "leak_item", str(lid), {"receipt_id": receipt})
    return receipt, lid
