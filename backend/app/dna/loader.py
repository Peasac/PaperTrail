"""Load the generated dataset (data/seeds/*.json) into the database. Owner: P2.

Called by `python -m app.cli seed` after the cast and the physical chain. Idempotent:
if questions already exist it does nothing. Writes one summarising ledger event per
file loaded, carrying the file's SHA-256 so anyone can check which dataset is loaded.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.core.config import REPO_ROOT
from app.core.security import sha256_hex
from app.db import models
from app.dna.content import seal

SEEDS = REPO_ROOT / "data" / "seeds"
# Former setters (no longer insiders) built the older part of the bank in earlier cycles.
OLD_BANK_DAYS = (420, 40)


def ensure_seeds() -> None:
    """data/seeds/*.json are generated (and gitignored): build them on first use."""
    if all((SEEDS / n).exists() for n in ("bank.json", "insiders.json")):
        return
    import subprocess
    import sys

    script = REPO_ROOT / "data" / "generate.py"
    subprocess.run([sys.executable, str(script), "--seed", "42"], check=True, capture_output=True)


def _read(name: str) -> tuple[dict[str, Any], str]:
    ensure_seeds()
    raw = (SEEDS / name).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def _users(db: Session) -> dict[str, models.User]:
    return {u.code: u for u in db.scalars(select(models.User))}


def load_bank(db: Session) -> dict[str, int]:
    if db.scalar(select(func.count(models.Question.id))):
        return {"questions": 0, "variants": 0, "decoys": 0}
    data, digest = _read("bank.json")
    users = _users(db)
    now = clock.now()
    rng_days = iter(range(10_000))
    counts = {"questions": 0, "variants": 0, "decoys": 0}
    for q in data["questions"]:
        creator = users.get(q["created_by"]) if q["created_by"] else None
        # current setters' questions are this cycle's (fresh); the rest are older bank items
        if creator is not None:
            created = now - timedelta(days=13, minutes=next(rng_days))
        else:
            span = OLD_BANK_DAYS[0] - OLD_BANK_DAYS[1]
            created = now - timedelta(days=OLD_BANK_DAYS[1] + (next(rng_days) * 37) % span)
        ct, nonce, wk = seal(q["variants"][0])
        row = models.Question(
            code=q["code"],
            family_id=q["family_id"],
            block_id=q["block_id"],
            subject=q["subject"],
            topic=q["topic"],
            difficulty=q["difficulty"],
            marks=q["marks"],
            is_decoy=q["is_decoy"],
            decoy_owner_user_id=users[q["decoy_owner"]].id if q["decoy_owner"] else None,
            ciphertext=ct,
            nonce=nonce,
            wrapped_key=wk,
            created_by=creator.id if creator else None,
            created_at=created,
        )
        db.add(row)
        db.flush()
        counts["decoys" if q["is_decoy"] else "questions"] += 1
        if len(q["variants"]) > 1:
            for i, v in enumerate(q["variants"]):
                ct, nonce, wk = seal(v)
                db.add(
                    models.Variant(
                        question_id=row.id,
                        variant_index=i,
                        ciphertext=ct,
                        nonce=nonce,
                        wrapped_key=wk,
                        sign_off_required=True,
                    )
                )
                counts["variants"] += 1
    db.flush()
    ledger.append(
        db,
        None,
        "platform.seed",
        "bank",
        "bank.json",
        {**counts, "sha256": digest, "seed": data["seed"]},
    )
    return counts


def load_insiders(db: Session) -> dict[str, int]:
    if db.scalar(select(func.count(models.Assignment.id))):
        return {"assignments": 0, "sessions": 0, "access_events": 0, "rough_sheets": 0}
    data, digest = _read("insiders.json")
    users = _users(db)
    now = clock.now()
    # generated times are minutes from 12:00 IST on the seed day, so working hours,
    # night owls and off-hours sessions land at the right local time
    ist = timedelta(hours=5, minutes=30)
    base = (clock.to_utc(now) + ist).replace(hour=12, minute=0, second=0, microsecond=0) - ist
    rooms = {r.name: r for r in db.scalars(select(models.Room))}
    by_code = {q.code: q for q in db.scalars(select(models.Question))}
    devices: dict[tuple[str, str], models.Device] = {}
    counts = {"assignments": 0, "sessions": 0, "access_events": 0, "rough_sheets": 0}

    def at(minutes: float) -> Any:
        return base + timedelta(minutes=minutes)

    for a in data["assignments"]:
        db.add(
            models.Assignment(
                user_id=users[a["user"]].id,
                stage=a["stage"],
                subject=a["subject"],
                block_id=a["block_id"],
                window_start=at(a["window_start_min"]),
                window_end=at(a["window_end_min"]),
                status="active" if at(a["window_end_min"]) > now else "ended",
            )
        )
        counts["assignments"] += 1
    for s in sorted(data["sessions"], key=lambda s: s["start_min"]):
        user = users[s["user"]]
        key = (s["user"], s["device"])
        if key not in devices:
            devices[key] = models.Device(
                user_id=user.id,
                label=s["device"],
                fingerprint_hash=sha256_hex(f"device:{s['device']}".encode()),
                registered_at=at(s["start_min"]),
            )
            db.add(devices[key])
            db.flush()
        sess = models.AccessSession(
            user_id=user.id,
            device_id=devices[key].id,
            room_id=rooms[s["room"]].id if s["room"] in rooms else None,
            token=secrets.token_hex(16),
            started_at=at(s["start_min"]),
            ended_at=at(s["end_min"]),
        )
        db.add(sess)
        db.flush()
        counts["sessions"] += 1
        for v in s["views"]:
            db.add(
                models.AccessEvent(
                    session_id=sess.id,
                    user_id=user.id,
                    question_id=by_code[v["q"]].id,
                    action=v["action"],
                    allowed=v["allowed"],
                    reason=v.get("reason"),
                    dwell_ms=v["dwell_ms"],
                    at=at(v["at_min"]),
                )
            )
            counts["access_events"] += 1
    for r in data["rough_sheets"]:
        issued = at(r["issued_min"])
        db.add(
            models.RoughSheet(
                serial=r["serial"],
                issued_to=users[r["user"]].id,
                issued_at=issued,
                returned_at=issued + timedelta(hours=7) if r["returned"] else None,
            )
        )
        counts["rough_sheets"] += 1
    db.flush()
    ledger.append(
        db,
        None,
        "platform.seed",
        "insiders",
        "insiders.json",
        {**counts, "sha256": digest, "seed": data["seed"]},
    )
    return counts


def raise_rough_alerts(db: Session) -> int:
    """Insiders whose last rough-sheet return came back short get an amber alert."""
    from app.exposure.service import mismatch_alert

    users = {u.id: u for u in db.scalars(select(models.User))}
    out: dict[Any, list[str]] = {}
    returned_any: set[Any] = set()
    for r in db.scalars(select(models.RoughSheet).order_by(models.RoughSheet.serial)):
        if r.returned_at is None:
            out.setdefault(r.issued_to, []).append(r.serial)
        else:
            returned_any.add(r.issued_to)
    n = 0
    for uid, serials in out.items():
        if uid in returned_any:  # a return happened and came back short
            mismatch_alert(db, users[uid], serials)
            n += 1
    return n


def seed_papers(db: Session) -> dict[str, Any]:
    """Compile paper v1, sign it with two officials, generate the codebook and booklets."""
    from app.compiler import schemas as cs
    from app.compiler import service as compiler
    from app.dna import booklets, codebook

    if db.scalar(select(func.count(models.Paper.id))):
        return {"paper": "exists"}
    admin = db.scalar(
        select(models.User).where(models.User.role == "admin").order_by(models.User.code)
    )
    paper, result, baselines = compiler.compile_paper(db, admin, cs.CompileIn())
    for code in ("O-01", "O-02"):
        official = db.scalar(select(models.User).where(models.User.code == code))
        assert official is not None
        compiler.approve(db, official, paper.id, "approve", "Seed: blueprint and exposure checked")
    cb = codebook.generate(db, admin, seed=42)
    bk = booklets.generate(db, admin, paper.id, seed=42)
    from app.seals.packing import seed_packed

    seed_packed(db)
    return {
        "paper_version": paper.version,
        "status": paper.status,
        "worst_exposure_pct": paper.worst_exposure_pct,
        "baseline_random": baselines["random"]["worst_exposure_pct"],
        "baseline_normal": baselines["normal"]["worst_exposure_pct"],
        "solve_ms": result.solve_ms,
        "codebook_positions": cb["positions"],
        "booklets": bk["count"],
    }


def seed_translations(db: Session) -> int:
    """Hindi versions (data/hindi.py) of what each translator handles, encrypted like the
    English ones. Written by the translator assigned to the block (decoys: their owner)."""
    if db.scalar(select(func.count(models.Translation.id))):
        return 0
    data, _ = _read("bank.json")
    by_code = {q.code: q for q in db.scalars(select(models.Question))}
    translator: dict[str, models.User] = {}
    for a, u in db.execute(
        select(models.Assignment, models.User)
        .join(models.User, models.User.id == models.Assignment.user_id)
        .where(models.Assignment.stage == "translate")
    ):
        if a.block_id:
            translator[a.block_id] = u
    owners = {u.id: u for u in translator.values()}
    n = 0
    for item in data["questions"]:
        hi = item.get("hi")
        q = by_code.get(item.get("code", ""))
        if not hi or q is None:
            continue
        who = (
            owners.get(q.decoy_owner_user_id)
            if q.is_decoy and q.decoy_owner_user_id
            else translator.get(q.block_id or "")
        )
        for i, (en, h) in enumerate(zip(item["variants"], hi, strict=True)):
            ct, nonce, wk = seal({**en, "text": h["text"], "options": h["options"]})
            db.add(
                models.Translation(
                    question_id=q.id,
                    variant_index=i,
                    lang="hi",
                    ciphertext=ct,
                    nonce=nonce,
                    wrapped_key=wk,
                    translated_by=who.id if who else None,
                )
            )
        db.flush()
        ledger.append(
            db,
            who.id if who else None,
            "dna.translate",
            "question",
            str(q.id),
            {"lang": "hi", "versions": len(hi)},
        )
        n += 1
    return n


def seed_all(db: Session) -> dict[str, Any]:
    from app.privacy.service import seed_identities

    out: dict[str, Any] = {"bank": load_bank(db), "insiders": load_insiders(db)}
    out["identities"] = seed_identities(db)
    out["translations"] = seed_translations(db)
    from app.dna.signoff import seed_signoffs

    out["signoff"] = seed_signoffs(db)
    from app.handoff.service import seed_handoffs

    out["handoffs"] = seed_handoffs(db)["handoffs"]
    out["rough_alerts"] = raise_rough_alerts(db) if out["insiders"]["rough_sheets"] else 0
    out["papers"] = seed_papers(db)
    return out
