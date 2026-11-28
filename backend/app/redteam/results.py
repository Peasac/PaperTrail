"""Results page: every measure from guide section 15, from our own runs. Owner: P3.

Runs in the background (about two minutes) and stores one `redteam_runs` row of
kind "results". Nothing here changes the demo data: what-if work happens in
memory or inside a savepoint that is rolled back.
"""

from __future__ import annotations

import random
import time
import uuid
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.core import clock
from app.db import models
from app.redteam import service as rt

JOB_KEY = "results_job"
CHANNELS = [
    ("original", "Original copy", 40),
    ("phone_photo", "Phone photo", 10),
    ("retype", "Retyped", 40),
    ("handwrite", "Handwritten", 10),
    ("paraphrase", "Paraphrased", 40),
    ("hindi", "Hindi copy", 20),
    ("mix", "Two copies mixed", 40),
    ("answer_key", "Answer key only", 40),
]


def _state(db: Session) -> dict[str, Any]:
    row = db.get(models.AppState, JOB_KEY)
    return dict(row.value) if row else {"running": False}


def set_state(db: Session, **v: Any) -> None:
    row = db.get(models.AppState, JOB_KEY)
    if row is None:
        db.add(models.AppState(key=JOB_KEY, value=v))
    else:
        row.value = {**row.value, **v}


def latest(db: Session) -> dict[str, Any]:
    run = db.scalar(
        select(models.RedTeamRun)
        .where(models.RedTeamRun.kind == "results")
        .order_by(models.RedTeamRun.created_at.desc())
        .limit(1)
    )
    st = _state(db)
    return {
        "running": bool(st.get("running")),
        "started_at": st.get("started_at"),
        "step": st.get("step"),
        "finished_at": clock.iso(run.created_at) if run else None,
        "result": run.result if run else None,
    }


# --------------------------------------------------------------------------- measures


def exposure(db: Session) -> dict[str, Any]:
    from app.compiler import service as compiler

    p = compiler.signed_paper(db)
    if p is None:
        return {}
    d = compiler.detail(db, p)
    return {
        "paper_version": d.version,
        "ours": d.worst_exposure_pct,
        "random": d.baselines.get("random"),
        "normal": d.baselines.get("normal"),
        "worst_user_code": d.worst_user_code,
    }


def attribution_channels(db: Session, seed: int) -> list[dict[str, Any]]:
    out = []
    for name, label, n in CHANNELS:
        r = rt.simulate(db, name, n, seed)
        out.append(
            {
                "channel": name,
                "label": label,
                "n": r["n"],
                "top1_accuracy": r["top1_accuracy"],
                "lead_rate": r["lead_rate"],
                "false_lead_rate": r["false_lead_rate"],
                "inconclusive_rate": r["inconclusive_rate"],
                "seconds": r["seconds"],
            }
        )
    return out


def feed_verdicts(db: Session) -> dict[str, Any]:
    """Every feed post that passes the keyword filter, read in memory, against its known truth."""
    from app.radar.preprocess import load
    from app.radar.service import analyse
    from app.radar.verdict import verdict
    from app.watch.sources.base import interesting
    from app.watch.sources.feed import posts, render

    rows = []
    for p in posts():
        att = p.get("attachment")
        if not interesting(p["text"], att is not None):
            continue
        imgs = [load(render(db, att))] if att else []
        _, decoded, matches, m = analyse(db, "" if imgs else p["text"], imgs)
        label, _ = verdict(
            matches,
            m.th,
            bool(decoded.get("qr_valid")),
            typography=decoded.get("typography") is not None,
        )
        rows.append(
            {"post": p["id"], "truth": p["truth"], "verdict": label, "ok": label == p["truth"]}
        )
    ok = sum(r["ok"] for r in rows)
    return {
        "items": len(rows),
        "correct": ok,
        "accuracy": round(ok / max(len(rows), 1), 3),
        "rows": rows,
    }


def phoenix_rebuilds(db: Session, trials: int, seed: int) -> dict[str, Any]:
    """Random leaks from the signed paper (3 to 12 questions, never more than the pool has
    spare families: past that no rebuild is possible and the advisor says cancel): can a
    fair paper be rebuilt, and how fast?"""
    from app.compiler import model
    from app.compiler import service as compiler
    from app.phoenix.service import _spec_like

    p = compiler.signed_paper(db)
    if p is None:
        return {}
    rng = random.Random(seed)
    its = compiler.items(db)
    fam = {it.id: it.family for it in its}
    exposure_map = compiler._exposure_str(db)
    base = _spec_like(db, p)
    spare = len({it.family for it in its}) - len(p.question_ids)
    hi = max(3, min(12, spare))
    ok, times, kept = 0, [], []
    for _ in range(trials):
        leaked = rng.sample(p.question_ids, rng.randint(3, hi))
        fams = {fam[q] for q in leaked}
        excl = base.exclude | {it.id for it in its if it.family in fams}
        keep = {q for q in p.question_ids if q not in excl}
        t0 = time.perf_counter()
        spec = model.Spec(**{**base.__dict__, "exclude": excl, "pin": keep, "time_limit_s": 5})
        res = model.solve(its, exposure_map, spec) or model.solve(
            its, exposure_map, model.Spec(**{**spec.__dict__, "pin": set()})
        )
        times.append((time.perf_counter() - t0) * 1000)
        if res is not None:
            ok += 1
            kept.append(len(set(res.chosen) & set(p.question_ids)))
    times.sort()
    return {
        "trials": trials,
        "success_rate": round(ok / trials, 3),
        "max_leak": hi,
        "median_ms": round(times[len(times) // 2]),
        "max_ms": round(times[-1]),
        "median_kept": sorted(kept)[len(kept) // 2] if kept else 0,
    }


def ledger_tamper(db: Session, trials: int, seed: int) -> dict[str, Any]:
    """Edit one copied ledger row at random (payload, type or time) and re-run the chain check."""
    from app.ledger.chain import check_chain

    cols = [c.name for c in models.LedgerEvent.__table__.columns]
    rows = [
        SimpleNamespace(**{c: getattr(r, c) for c in cols})
        for r in db.scalars(select(models.LedgerEvent).order_by(models.LedgerEvent.seq))
    ]
    # if the real chain is already broken (the tamper demo was run), measure on the
    # intact rows before the break, and say so
    broken_at, _ = check_chain(rows)  # type: ignore[arg-type]
    if broken_at is not None:
        rows = [r for r in rows if r.seq < broken_at]
    rng = random.Random(seed)
    caught = 0
    for _ in range(trials if rows else 0):
        i = rng.randrange(len(rows))
        copy = list(rows)
        r = SimpleNamespace(**vars(rows[i]))
        field = rng.choice(["payload", "type", "at"])
        if field == "payload":
            r.payload = {**(r.payload or {}), "edited": True}
        elif field == "type":
            r.type = r.type + ".x"
        else:
            r.at = r.at + timedelta(seconds=1)
        copy[i] = r
        bad, _ = check_chain(copy)  # type: ignore[arg-type]
        caught += int(bad == r.seq)
    return {
        "trials": trials,
        "detected": caught,
        "rate": round(caught / trials, 3),
        "rows": len(rows),
        "already_broken_at": broken_at,
    }


def sealchain_flags(db: Session, seed: int) -> dict[str, Any]:
    """Crafted wrong-place, duplicate, early-opening and missed-scan cases in a savepoint
    that is rolled back afterwards."""
    from app.seals import alerts as engine
    from app.seals import service as seals
    from app.seals.geo import haversine_m

    rng = random.Random(seed)
    o1 = db.scalar(select(models.User).where(models.User.code == "O-01"))
    assert o1 is not None
    sites = {s.id: s for s in db.scalars(select(models.Site))}
    centres = [s for s in sites.values() if s.kind == "centre"]
    exam = db.scalar(select(models.Exam).order_by(models.Exam.starts_at).limit(1))
    assert exam is not None
    start = clock.to_utc(exam.starts_at)
    out: dict[str, Any] = {}
    sp = db.begin_nested()
    try:
        envs = list(
            db.scalars(
                select(models.Packet)
                .where(models.Packet.type == "envelope", models.Packet.status == "at_centre")
                .order_by(models.Packet.id)
            )
        )
        rng.shuffle(envs)
        now = clock.now()

        def run(kind: str, packets: list[models.Packet], act: Any) -> None:
            hit = 0
            for p in packets:
                raised = act(p)
                hit += int(any(a.kind in kind.split("|") for a in raised))
            out[kind.split("|")[0]] = {
                "cases": len(packets),
                "flagged": hit,
                "rate": round(hit / max(len(packets), 1), 3),
            }

        def wrong_place(p: models.Packet) -> list[Any]:
            c = sites[p.centre_site_id]
            off = rng.uniform(0.008, 0.03)
            return seals.record_scan(
                db, o1, p.qr_payload, c.lat + off, c.lng, 10, now, "results", server_time=now
            )[1]

        def duplicate(p: models.Packet) -> list[Any]:
            c = sites[p.centre_site_id]
            other = max(centres, key=lambda s: haversine_m(s.lat, s.lng, c.lat, c.lng))
            seals.record_scan(
                db, o1, p.qr_payload, other.lat, other.lng, 10, now, "results", server_time=now
            )
            t2 = now + timedelta(minutes=2)
            return seals.record_scan(
                db, o1, p.qr_payload, c.lat, c.lng, 10, t2, "results", server_time=t2
            )[1]

        def early(p: models.Packet) -> list[Any]:
            c = sites[p.centre_site_id]
            t = start - timedelta(
                minutes=rng.randint(35, 70)
            )  # after arrival, before the opening window
            return seals.record_scan(
                db, o1, p.qr_payload, c.lat, c.lng, 10, t, "results", server_time=t
            )[1]

        run("wrong_place", envs[0:5], wrong_place)
        run("duplicate_qr", envs[5:10], duplicate)
        # an early opening needs an envelope that has already arrived (else it is a late arrival)
        arrived = [p for p in envs[10:] if 4 in seals.scanned_seqs(db, p)]
        run("opened_early", arrived[:5], early)
        # missed: every packet with a passed window and no scan, judged 1 min after the start
        later = start + timedelta(minutes=1)
        expected = flagged = 0
        for p in db.scalars(select(models.Packet).order_by(models.Packet.id)):
            done = seals.scanned_seqs(db, p)
            due = [
                cp
                for cp in seals.checkpoints_of(db, p.id)
                if clock.to_utc(cp.window_end) < later and cp.seq not in done
            ]
            if not due:
                continue
            expected += 1
            raised: list[models.Alert] = []
            engine._evaluate_packet(db, p, later, raised)
            have = db.scalars(select(models.Alert.kind).where(models.Alert.packet_id == p.id))
            flagged += int(any(k in ("missed_scan", "opening_not_scanned") for k in have))
        out["missed_scan"] = {
            "cases": expected,
            "flagged": flagged,
            "rate": round(flagged / max(expected, 1), 3),
        }
        out.update(_trip_cases(db, rng, now))
    finally:
        sp.rollback()
    return out


def _trip_cases(db: Session, rng: random.Random, now: Any) -> dict[str, Any]:
    """Driver tracking: crafted drives along real legs (warehouse -> centre). Five vans
    park for 20 min, five swing 4 km off route, five go silent for 12 min; five drive
    normally and must raise nothing. Runs inside the caller's savepoint."""
    from app.seals import alerts as engine
    from app.seals import tracking

    legs = list(db.scalars(select(models.Trip).order_by(models.Trip.packet_id)))
    driver = db.scalar(select(models.User).where(models.User.role == "controller"))
    if not legs or driver is None:
        return {}
    for t in legs:
        t.status = "ended"
    db.flush()
    found: dict[str, list[int]] = {}
    for kind in ("vehicle_stopped", "off_route", "tracking_lost", "normal"):
        hits = []
        for i in range(5):
            base = legs[i % len(legs)]
            a, b = tracking.ends(db, base)
            minutes = 40
            t = models.Trip(
                packet_id=base.packet_id,
                driver_id=driver.id,
                from_checkpoint_id=a.id,
                to_checkpoint_id=b.id,
                started_at=now - timedelta(minutes=minutes),
                status="active",
            )
            db.add(t)
            db.flush()
            road = tracking.path((a.lat, a.lng), (b.lat, b.lng), minutes, rng)
            if kind == "vehicle_stopped":  # parked from minute 15 to the end, half way
                road = road[:15] + [road[15]] * (len(road) - 15)
            if kind == "off_route":
                lat, lng = road[20]
                road[20] = (lat + 0.03, lng + 0.03)  # about 4 km away
            if kind == "tracking_lost":
                road = road[:28]  # nothing for the last 12 minutes
            if kind == "normal":
                road = road[: len(road) - 1]
            for j, (lat, lng) in enumerate(road):
                db.add(
                    models.TripPing(
                        trip_id=t.id,
                        at=now - timedelta(minutes=minutes - j),
                        lat=lat,
                        lng=lng,
                        accuracy_m=12,
                        server_time=now,
                    )
                )
            db.flush()
            raised: list[models.Alert] = []
            tracking.evaluate_trips(db, engine._raise_once, raised, [t.packet_id], now)
            kinds = {x.kind for x in raised}
            hits.append(int(bool(kinds) if kind == "normal" else kind in kinds))
            t.status = "ended"
            db.flush()
        found[kind] = hits
    out: dict[str, Any] = {}
    for kind in ("vehicle_stopped", "off_route", "tracking_lost"):
        h = found[kind]
        out[kind] = {"cases": len(h), "flagged": sum(h), "rate": round(sum(h) / len(h), 3)}
    out["trip_false_alarms"] = {
        "cases": len(found["normal"]),
        "flagged": sum(found["normal"]),
        "rate": round(sum(found["normal"]) / len(found["normal"]), 3),
    }
    return out


def booklet_decode(db: Session, trials: int, seed: int) -> dict[str, Any]:
    """Random booklet pages through the phone-photo attack (JPEG 60, 1280 px):
    does the signed QR still decode?"""
    from app.dna.booklets import verify
    from app.radar.preprocess import decode_qr, load
    from app.redteam.attacks.image import phone_photo

    rng = random.Random(seed)
    ids = list(db.scalars(select(models.Booklet.id)))
    ok = 0
    for _ in range(trials):
        bid = rng.choice(ids)
        art = phone_photo(rt.base_artifact(db, {"kind": "booklet", "booklet_id": bid}), rng)
        assert art.image is not None
        ok += int(any(verify(db, p) == bid for p in decode_qr(load(art.image))))
    return {"trials": trials, "decoded": ok, "rate": round(ok / trials, 3)}


def typography_layer(db: Session, trials: int, seed: int) -> dict[str, Any]:
    """The typography booklet ID (dna/typography.py) on random booklet page 1s: clean,
    screenshot, phone photo, and a clean page with the QR cut off. Wrong IDs are counted."""
    import io

    from PIL import Image

    from app.dna.booklets import render_booklet_page
    from app.radar import typography
    from app.redteam.artifact import Artifact
    from app.redteam.attacks.image import phone_photo, screenshot

    rng = random.Random(seed)
    ids = list(db.scalars(select(models.Booklet.id)))
    out = {k: 0 for k in ("clean", "screenshot", "phone_photo", "qr_cut_off")}
    wrong = 0
    for _ in range(trials):
        bid = rng.choice(ids)
        png = render_booklet_page(db, bid, 1)
        page = Image.open(io.BytesIO(png))
        cut = page.crop((0, int(page.height * 0.1), page.width, page.height))  # QR gone
        cases = {
            "clean": page,
            "screenshot": Image.open(
                io.BytesIO(screenshot(Artifact("image", "", image=png), rng).image or b"")
            ),
            "phone_photo": Image.open(
                io.BytesIO(phone_photo(Artifact("image", "", image=png), rng).image or b"")
            ),
            "qr_cut_off": cut,
        }
        for name, img in cases.items():
            t = typography.decode(img, ids)
            if t is None:
                continue
            if t["booklet_id"] == bid:
                out[name] += 1
            else:
                wrong += 1
    return {
        "trials": trials,
        **{k: {"decoded": v, "rate": round(v / trials, 3)} for k, v in out.items()},
        "wrong": wrong,
    }


def watch_latency(db: Session) -> dict[str, Any]:
    from app.core.config import settings

    rows = []
    for leak, alert in db.execute(
        select(models.LeakItem, models.Alert)
        .join(models.Alert, models.Alert.leak_id == models.LeakItem.id)
        .where(models.LeakItem.source != "redteam")
    ):
        rows.append(
            (clock.to_utc(alert.created_at) - clock.to_utc(leak.first_seen_at)).total_seconds()
        )
    rows.sort()
    return {
        "alerts": len(rows),
        "median_seconds": round(rows[len(rows) // 2], 1) if rows else None,
        "max_seconds": round(rows[-1], 1) if rows else None,
        "check_interval_minutes": settings.watch_interval_minutes,
    }


def run_all(db: Session, actor_id: uuid.UUID | None, seed: int = 7) -> dict[str, Any]:
    from app.attribution.service import tau
    from app.platform.service import summary

    t0 = time.perf_counter()
    steps: list[tuple[str, Any]] = [
        ("exposure", lambda: exposure(db)),
        ("attribution", lambda: attribution_channels(db, seed)),
        ("feed", lambda: feed_verdicts(db)),
        ("phoenix", lambda: phoenix_rebuilds(db, 20, seed)),
        ("ledger", lambda: ledger_tamper(db, 200, seed)),
        ("sealchain", lambda: sealchain_flags(db, seed)),
        ("booklet_decode", lambda: booklet_decode(db, 20, seed)),
        ("typography", lambda: typography_layer(db, 20, seed)),
        ("leakwatch", lambda: watch_latency(db)),
    ]
    result: dict[str, Any] = {}
    for name, fn in steps:
        result[name] = fn()
    cal = db.scalar(
        select(models.RedTeamRun)
        .where(models.RedTeamRun.kind == "calibrate")
        .order_by(models.RedTeamRun.created_at.desc())
        .limit(1)
    )
    channels = result["attribution"]
    runs = sum(c["n"] for c in channels)
    result["false_leads"] = {
        "tau_log10": tau(db),
        "calibration": cal.result if cal else None,
        "runs": runs,
        "false_leads": round(sum(c["false_lead_rate"] * c["n"] for c in channels)),
    }
    lc = summary(db)["leak_clock"]
    result["leak_clock"] = {
        k: (clock.iso(v) if hasattr(v, "isoformat") else v) for k, v in lc.items()
    }
    from app.radar import engines

    result["engines"] = engines.status()  # which engines produced these numbers
    result["seconds"] = round(time.perf_counter() - t0, 1)
    db.add(
        models.RedTeamRun(
            kind="results", params={"seed": seed}, result=result, created_at=clock.now()
        )
    )
    ledger.append(
        db,
        actor_id,
        "redteam.results",
        "redteam",
        "results",
        {
            "seed": seed,
            "seconds": result["seconds"],
            "ledger_detected": result["ledger"]["rate"],
            "feed_accuracy": result["feed"]["accuracy"],
        },
    )
    return result
