"""Red Team Lab (module 8). Owner: P3.

attack(): one artifact through the real pipeline (stored as a leak with source
"redteam"), then which ID layers survived and whether attribution held.
montecarlo(): N runs with random insiders, in memory, for accuracy and the
false-lead rate. calibrate(): sets tau so innocent insiders cross it less than
1 time in 1,000 (results labelled as coming from our own Red Team runs).
"""

from __future__ import annotations

import random
import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.attribution import lr
from app.attribution import service as attribution
from app.core.config import settings
from app.db import models
from app.redteam.artifact import Artifact
from app.redteam.attacks import image as img_attacks
from app.redteam.attacks import text as txt_attacks
from app.redteam.registry import ATTACKS

ARTIFACT_DIR = "redteam"
IMAGE_MC_MAX = 40


def insiders_with_copies(db: Session) -> list[str]:
    from app.exposure.service import exposure_sets

    return sorted(c for c, qs in exposure_sets(db).items() if len(qs) >= 8)


def hindi_holders(db: Session) -> set[str]:
    """Insiders whose copy has Hindi versions (the translators who wrote them)."""
    rows = db.scalars(
        select(models.User.code)
        .join(models.Translation, models.Translation.translated_by == models.User.id)
        .distinct()
    )
    return set(rows)


def base_artifact(db: Session, target: dict[str, Any]) -> Artifact:
    from app.dna.booklets import booklet_pdf, render_booklet_page
    from app.dna.copies import render_copy

    if target["kind"] == "insider_copy":
        code = target["user_code"]
        text = render_copy(db, code, "text")
        png = render_copy(db, code, "png")
        img = png if isinstance(png, bytes) else png.encode()
        hi = str(render_copy(db, code, "text", lang="hi")) if code in hindi_holders(db) else ""
        return Artifact(
            "image", str(text), image=img, source_users=[code], note="insider copy", text_hi=hi
        )
    bid = int(target["booklet_id"])
    import pymupdf as fitz

    with fitz.open(stream=booklet_pdf(db, bid), filetype="pdf") as d:
        text = d[0].get_text()
    return Artifact(
        "image", text, image=render_booklet_page(db, bid, 1), booklet_id=bid, note="booklet page"
    )


def apply(db: Session, name: str, base: Artifact, rng: random.Random) -> Artifact:
    if name == "original":  # the copy exactly as issued, as text
        return Artifact("text", base.text, source_users=base.source_users, note="original copy")
    if name == "phone_photo":
        return img_attacks.phone_photo(base, rng)
    if name == "screenshot":
        return img_attacks.screenshot(base, rng)
    if name == "retype":
        return txt_attacks.retype(base, rng)
    if name == "handwrite":
        return txt_attacks.handwrite(base, rng)
    if name == "paraphrase":
        return txt_attacks.paraphrase(base, rng)
    if name == "hindi":
        return txt_attacks.hindi(base, rng)
    if name == "answer_key":
        return txt_attacks.answer_key(base, rng)
    if name == "dilute":
        from app.radar.match import public_corpus

        return txt_attacks.dilute(base, rng, public_corpus())
    if name == "mix":
        partner = _partner(db, base.source_users[0], rng)
        other = base_artifact(db, {"kind": "insider_copy", "user_code": partner})
        return txt_attacks.mix(base, other, rng)
    raise ValueError(f"unknown attack {name}")


def _partner(db: Session, code: str, rng: random.Random) -> str:
    """Another insider, preferably one sharing the subject."""
    users = {u.code: u for u in db.scalars(select(models.User))}
    pool = [
        c for c in insiders_with_copies(db) if c != code and users[c].subject == users[code].subject
    ]
    pool = pool or [c for c in insiders_with_copies(db) if c != code]
    return rng.choice(pool)


def _analyse(db: Session, art: Artifact) -> tuple[dict[str, Any], list[Any], Any]:
    from app.radar.preprocess import load
    from app.radar.service import analyse

    imgs = [load(art.image)] if art.kind == "image" and art.image else []
    _, decoded, matches, m = analyse(db, "" if imgs else art.text, imgs)
    return decoded, matches, m


def layers(
    art: Artifact, decoded: dict[str, Any], matches: list[Any], book: dict[str, Any]
) -> dict[str, bool]:
    src = art.source_users[0] if art.source_users else None
    mine = book.get(src, {}) if src else {}

    def agrees(m: Any, idx: int) -> bool:
        e = mine.get(m.question_id)
        return e is not None and (
            e[0] == m.variant_index if idx == 0 else list(e[1]) == list(m.option_perm or [])
        )

    return {
        "variants": any(m.variant_index is not None and m.k > 1 and agrees(m, 0) for m in matches)
        if src
        else False,
        "option_order": any(m.option_perm is not None and agrees(m, 1) for m in matches)
        if src
        else False,
        "decoy": any(m.is_decoy_hit for m in matches),
        "qr": bool(decoded.get("qr_valid")),
        "trustmark": False,  # optional extra; not installed in this build
        "order_set": decoded.get("order_set") is not None,
        "typography": decoded.get("typography") is not None,
    }


def _save(db: Session, art: Artifact) -> str:
    d = settings.STORAGE_DIR / ARTIFACT_DIR
    d.mkdir(parents=True, exist_ok=True)
    jpeg = bool(art.image) and art.image[:3] == b"\xff\xd8\xff"  # type: ignore[index]
    ext = "jpg" if jpeg else "png" if art.kind == "image" and art.image else "txt"
    name = f"{uuid.uuid4().hex}.{ext}"
    (d / name).write_bytes(art.image if art.kind == "image" and art.image else art.text.encode())
    return name


def run_attack(
    db: Session, actor: models.User, name: str, target: dict[str, Any], seed: int
) -> dict[str, Any]:
    from app.radar.service import ingest, process_leak

    if name not in ATTACKS:
        raise ValueError(f"unknown attack {name}")
    if target["kind"] not in ATTACKS[name].targets:
        raise ValueError(
            f"{ATTACKS[name].label} cannot target a {target['kind'].replace('_', ' ')}"
        )
    if name == "edit_log":
        return _edit_log(db, actor)
    rng = random.Random(seed)
    base = base_artifact(db, target)
    art = apply(db, name, base, rng)
    fname = _save(db, art)
    data: bytes | str = art.image if art.kind == "image" and art.image else art.text
    lid = ingest(
        db, "redteam", data, f"{name}:{target.get('user_code') or target.get('booklet_id')}"
    )
    leak = process_leak(db, lid)
    att = attribution.stored(db, lid)
    leak_row = db.get(models.LeakItem, lid)
    decoded = dict(leak_row.decoded or {}) if leak_row else {}
    from app.dna.codebook import positions

    ks = {str(q): k for q, k in positions(db).items()}
    obs = [
        type(
            "M",
            (),
            {
                "question_id": x.question_id,
                "variant_index": x.variant_index,
                "option_perm": x.option_perm,
                "is_decoy_hit": x.is_decoy_hit,
                "k": max(1, ks.get(x.question_id, 0)),
            },
        )()
        for x in leak.matches
    ]
    ctx = attribution.context(db)
    lay = layers(art, decoded, obs, ctx["book"])
    top = att.ranked[0] if att and att.ranked else None
    if target["kind"] == "booklet":
        held = (
            decoded.get("booklet_id") == target["booklet_id"]
            or (decoded.get("typography") or {}).get("booklet_id") == target["booklet_id"]
            or decoded.get("order_set") is not None
        )
    else:
        held = bool(att and att.status == "lead" and top and top.user_code in art.source_users)
    out = {
        "artifact_url": f"/api/redteam/artifacts/{fname}",
        "preview_text": (leak.ocr_text or art.text)[:1500]
        if art.kind == "image"
        else art.text[:1500],
        "leak_id": str(lid),
        "layers_survived": lay,
        "attribution_held": held,
        "top": {"user_code": top.user_code, "log10_lr": top.log10_lr, "status": att.status}
        if top and att
        else None,
        "matched": len(leak.matches),
        "verdict": leak.verdict.label if leak.verdict else None,
        "note": art.note,
        "planted": art.source_users,
    }
    db.add(
        models.RedTeamRun(
            kind="attack", params={"attack": name, "target": target, "seed": seed}, result=out
        )
    )
    ledger.append(
        db,
        actor.id,
        "redteam.attack",
        "leak_item",
        str(lid),
        {"attack": name, "held": held, "seed": seed},
    )
    return out


def _edit_log(db: Session, actor: models.User) -> dict[str, Any]:
    from app.ledger.service import tamper, verify

    if not settings.DEMO_MODE:
        raise PermissionError("Editing the log is a demo attack and needs DEMO_MODE=true")
    seq = int(
        db.scalar(
            select(models.LedgerEvent.seq)
            .order_by(models.LedgerEvent.seq.desc())
            .offset(5)
            .limit(1)
        )
        or 1
    )
    tamper(db, actor.id, seq, "payload", {"edited": "by the red team"})
    db.flush()
    v = verify(db)
    return {
        "artifact_url": None,
        "preview_text": f"Ledger row {seq} edited directly in the database.",
        "leak_id": None,
        "layers_survived": {
            "variants": False,
            "option_order": False,
            "decoy": False,
            "qr": False,
            "trustmark": False,
            "order_set": False,
            "typography": False,
        },
        "attribution_held": not v.ok,  # held = the edit was caught
        "top": None,
        "matched": 0,
        "verdict": None,
        "note": f"verify: {'ok' if v.ok else f'fails at seq {v.first_bad_seq}'}",
        "planted": [],
        "ledger_ok": v.ok,
        "first_bad_seq": v.first_bad_seq,
    }


# --------------------------------------------------------------------------- Monte Carlo


def _score(ctx: dict[str, Any], matches: list[Any], guess_max: float) -> list[lr.Score]:
    obs = [
        lr.Obs(
            question_id=x.question_id,
            variant_index=x.variant_index,
            option_perm=x.option_perm,
            guessability=x.guessability,
            k=ctx["k"].get(x.question_id, 1),
            is_decoy=x.is_decoy_hit,
        )
        for x in matches
    ]
    return lr.score_all(
        obs,
        ctx["exposure"],
        ctx["book"],
        ctx["decoy_owner"],
        ctx["behaviour"],
        settings.ATTRIBUTION_EPSILON,
        guess_max,
    )


def simulate(db: Session, name: str, n: int, seed: int, tau: float | None = None) -> dict[str, Any]:
    if name != "original" and (name not in ATTACKS or name == "edit_log"):
        raise ValueError(f"{name} cannot run in Monte Carlo")
    if name in ATTACKS and ATTACKS[name].image:
        n = min(n, IMAGE_MC_MAX)
    rng = random.Random(seed)
    ctx = attribution.context(db)
    t = attribution.tau(db) if tau is None else tau
    users = insiders_with_copies(db)
    if name == "hindi":  # only translators hold a Hindi version
        users = [u for u in users if u in hindi_holders(db)] or users
    bases: dict[str, Artifact] = {}
    planted_scores: list[float] = []
    others: list[float] = []
    top1 = false_lead = inconclusive = lead_ok = 0
    t0 = time.perf_counter()
    for _ in range(n):
        code = rng.choice(users)
        if code not in bases:
            bases[code] = base_artifact(db, {"kind": "insider_copy", "user_code": code})
        art = apply(db, name, bases[code], rng)
        _, matches, m = _analyse(db, art)
        scores = _score(ctx, matches, m.th["guess_max"])
        status = lr.decide(scores, t) if matches else "inconclusive"
        by = {s.user_code: s for s in scores}
        planted_scores += [by[c].log10_lr for c in art.source_users if c in by]
        others += [s.log10_lr for s in scores if s.user_code not in art.source_users]
        if scores and scores[0].user_code in art.source_users:
            top1 += 1
        if status == "lead" and scores[0].user_code not in art.source_users:
            false_lead += 1
        if status == "inconclusive":
            inconclusive += 1
        if status == "lead" and scores[0].user_code in art.source_users:
            lead_ok += 1
    return {
        "attack": name,
        "n": n,
        "top1_accuracy": round(top1 / n, 3),
        "false_lead_rate": round(false_lead / n, 4),
        "inconclusive_rate": round(inconclusive / n, 3),
        "lead_rate": round(lead_ok / n, 3),
        "tau_log10": t,
        "distributions": {
            "planted_source": [round(x, 2) for x in planted_scores],
            "others": [round(x, 2) for x in others],
        },
        "seconds": round(time.perf_counter() - t0, 1),
    }


def montecarlo(db: Session, actor: models.User, name: str, n: int, seed: int) -> dict[str, Any]:
    out = simulate(db, name, n, seed)
    db.add(
        models.RedTeamRun(
            kind="montecarlo",
            params={"attack": name, "n": n, "seed": seed},
            result={k: v for k, v in out.items() if k != "distributions"},
        )
    )
    ledger.append(
        db,
        actor.id,
        "redteam.montecarlo",
        "redteam",
        name,
        {
            "n": out["n"],
            "top1_accuracy": out["top1_accuracy"],
            "false_lead_rate": out["false_lead_rate"],
        },
    )
    return out


def calibrate(db: Session, actor: models.User, n: int, target: float, seed: int) -> dict[str, Any]:
    """Innocent insiders' scores over text attacks; tau = the smallest value they cross
    no more than `target` of the time (only innocents who could have seen most of the
    leak, coverage >= 0.8, can become a lead at all)."""
    rng = random.Random(seed)
    ctx = attribution.context(db)
    users = insiders_with_copies(db)
    bases = {c: base_artifact(db, {"kind": "insider_copy", "user_code": c}) for c in users}
    innocent: list[float] = []
    planted: list[float] = []
    for i in range(n):
        name = ("retype", "paraphrase", "handwrite_text", "mix")[i % 4]
        code = rng.choice(users)
        if name == "handwrite_text":  # the memory attack without the OCR step (fast)
            art = txt_attacks.handwrite(bases[code], rng)
            art = art.with_(kind="text", image=None)
        else:
            art = apply(db, name, bases[code], rng)
        _, matches, m = _analyse(db, art)
        for s in _score(ctx, matches, m.th["guess_max"]):
            if s.user_code in art.source_users:
                planted.append(s.log10_lr)
            elif s.coverage >= lr.LEAD_COVERAGE:
                innocent.append(s.log10_lr)
            else:
                innocent.append(float("-inf"))
    innocent.sort()
    k = int((1 - target) * len(innocent))
    q = innocent[min(k, len(innocent) - 1)] if innocent else 0.0
    tau = round(max(2.0, (q if q != float("-inf") else 0.0) + 0.5), 2)
    achieved = sum(1 for x in innocent if x >= tau) / max(len(innocent), 1)
    detect = sum(1 for x in planted if x >= tau) / max(len(planted), 1)
    attribution.set_tau(
        db, tau, {"n": n, "target_false_lead_rate": target, "achieved": achieved, "seed": seed}
    )
    out = {
        "tau_log10": tau,
        "achieved_false_lead_rate": round(achieved, 5),
        "planted_above_tau": round(detect, 3),
        "innocent_samples": len(innocent),
        "n": n,
    }
    db.add(
        models.RedTeamRun(
            kind="calibrate", params={"n": n, "target": target, "seed": seed}, result=out
        )
    )
    ledger.append(db, actor.id, "redteam.calibrate", "redteam", "tau", out)
    return out


def recent_runs(db: Session, limit: int = 20) -> list[models.RedTeamRun]:
    return list(
        db.scalars(
            select(models.RedTeamRun).order_by(models.RedTeamRun.created_at.desc()).limit(limit)
        )
    )
