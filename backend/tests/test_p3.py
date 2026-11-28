"""LeakRadar, Attribution, LeakWatch, Red Team Lab and Evidence Desk (P3), end to end."""

from __future__ import annotations

import io
import random
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.attribution.schemas import NOTICE
from app.attribution.service import attribute
from app.core import clock
from app.db import models
from app.dna.copies import render_copy
from app.dna.loader import seed_all
from app.main import create_app
from app.radar.match import public_corpus
from app.radar.service import ingest, leak_clock, process_leak
from app.redteam import service as rt
from app.seals.generator import seed_chain
from tests.conftest import login


@pytest.fixture
def full(seeded: Session) -> Session:
    seed_chain(seeded)
    seed_all(seeded)
    seeded.commit()
    return seeded


@pytest.fixture
def api(full: Session) -> TestClient:
    with TestClient(create_app()) as c:
        yield c  # type: ignore[misc]


def _t07_leak(db: Session, n: int = 12, seed: int = 1) -> str:
    text = str(render_copy(db, "T-07", "text"))
    lines = text.strip().split("\n")
    qs = ["\n".join(lines[i : i + 5]) for i in range(0, len(lines), 5)]
    random.Random(seed).shuffle(qs)
    return "\n".join(qs[:n])


def test_known_leak_matches_and_ranks_its_source_first(full: Session) -> None:
    lid = ingest(full, "upload", _t07_leak(full), None)
    leak = process_leak(full, lid)
    assert leak.status == "done" and leak.verdict and leak.verdict.label == "real"
    assert len(leak.matches) >= 10
    t07 = exposure_of(full, "T-07")
    assert sum(m.question_id in t07 for m in leak.matches) >= 10
    att = attribute(full, lid)
    assert att.status == "lead" and att.ranked[0].user_code == "T-07"
    assert att.ranked[0].coverage >= 0.8 and att.notice == NOTICE
    assert att.ranked[0].log10_lr >= (att.tau_log10 or 0)


def exposure_of(db: Session, code: str) -> set[str]:
    from app.exposure.service import exposure_sets

    return {str(q) for q in exposure_sets(db)[code]}


def test_guess_paper_is_not_our_paper_and_stays_inconclusive(full: Session) -> None:
    text = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(public_corpus()[:25]))
    lid = ingest(full, "upload", text, None)
    leak = process_leak(full, lid)
    assert leak.verdict and leak.verdict.label == "not_our_paper"
    assert attribute(full, lid).status == "inconclusive"


def test_booklet_photo_decodes_the_qr_and_maps_the_envelope(full: Session) -> None:
    admin = full.scalar(select(models.User).where(models.User.role == "admin"))
    assert admin is not None
    out = rt.run_attack(full, admin, "phone_photo", {"kind": "booklet", "booklet_id": 7731}, 5)
    assert out["layers_survived"]["qr"] is True and out["attribution_held"] is True
    att = attribute(full, uuid.UUID(out["leak_id"]))
    chain = att.booklet_chain
    assert (
        chain is not None and chain.envelope.packet_id == "E-4471" and chain.booklet.set_code == "C"
    )


def test_handwritten_copy_through_ocr(full: Session) -> None:
    admin = full.scalar(select(models.User).where(models.User.role == "admin"))
    assert admin is not None
    out = rt.run_attack(full, admin, "handwrite", {"kind": "insider_copy", "user_code": "T-07"}, 1)
    assert out["verdict"] == "real" and out["matched"] >= 8
    assert out["top"]["user_code"] == "T-07"


def test_upload_api_processes_in_background(api: TestClient, full: Session) -> None:
    h = login(api, "investigator")
    r = api.post("/api/leaks", headers=h, data={"text": _t07_leak(full, seed=2)})
    assert r.status_code == 202 and r.json()["status"] == "processing"
    lid = r.json()["leak_id"]
    leak = api.get(f"/api/leaks/{lid}", headers=h).json()
    assert leak["status"] == "done" and leak["verdict"]["label"] == "real"
    att = api.get(f"/api/leaks/{lid}/attribution", headers=h).json()
    assert att["notice"] == NOTICE and att["ranked"][0]["user_code"] == "T-07"
    again = api.post("/api/leaks", headers=h, data={"text": _t07_leak(full, seed=2)}).json()
    assert again["duplicate_of"] == lid
    assert (
        api.post("/api/leaks", headers=h, files={"file": ("x.png", b"not an image")}).status_code
        == 415
    )
    assert (
        api.post("/api/leaks", headers=login(api, "official"), data={"text": "x"}).status_code
        == 403
    )


def test_tipline_limits(api: TestClient, full: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.api import watch as watch_api

    watch_api.tip_limiter.reset()
    png = render_copy(full, "T-07", "png")
    ok = api.post(
        "/api/tipline", files={"file": ("tip.png", png, "image/png")}, data={"note": "found this"}
    )
    assert ok.status_code == 200 and ok.json()["message"] == "Thank you. Your tip was received."
    assert (
        api.post("/api/tipline", files={"file": ("a.png", b"GIF89a....", "image/png")}).status_code
        == 415
    )
    monkeypatch.setattr(watch_api.settings, "TIPLINE_MAX_MB", 0)
    assert (
        api.post("/api/tipline", files={"file": ("big.png", png, "image/png")}).status_code == 413
    )
    monkeypatch.setattr(watch_api.settings, "TIPLINE_MAX_MB", 10)
    for _ in range(12):
        last = api.post("/api/tipline", files={"file": ("a.png", b"GIF89a", "image/png")})
    assert last.status_code == 429
    tip = full.scalar(select(models.Tip))
    assert tip is not None and tip.receipt_id == ok.json()["receipt_id"]


def test_leakwatch_feed_follows_the_clock(api: TestClient, full: Session) -> None:
    h = login(api, "admin")
    r = api.post("/api/watch/run", headers=h, json={"sources": ["feed", "telegram"]}).json()
    assert r["new_items"] >= 3 and any(
        e["source"] == "telegram" for e in r["errors"]
    )  # not configured here
    feed = api.get("/api/watch/feed", headers=h).json()
    labels = {f["source_ref"].split("/")[-1]: (f["verdict"] or {}).get("label") for f in feed}
    assert labels["f05"] == "real"  # T-07's handwritten pages
    assert labels["f02"] == "not_our_paper"  # the coaching guess paper
    assert "f15" not in labels  # the booklet photo is not posted yet
    # fast-forward to 30 minutes before the exam: the centre-212 photo appears
    exam = full.scalar(select(models.Exam))
    assert exam is not None
    clock.set_to(clock.to_utc(exam.starts_at) - timedelta(minutes=30))
    api.post("/api/watch/run", headers=h, json={"sources": ["feed"]})
    feed = api.get("/api/watch/feed", headers=h).json()
    post = next(f for f in feed if f["source_ref"].endswith("/f15"))
    leak = api.get(f"/api/leaks/{post['leak_id']}", headers=h).json()
    assert leak["booklet"]["booklet_id"] == 7731 and leak["booklet"]["envelope_id"] == "E-4471"
    alerts = api.get("/api/alerts", headers=h).json()
    assert any(a["kind"] == "leak_match" and "7731" in a["message"] for a in alerts)
    lc = leak_clock(full)
    assert lc["first_seen_at"] is not None and lc["first_lead_at"] is not None
    status = api.get("/api/watch/status", headers=h).json()
    assert {s["name"] for s in status["sources"]} == {"feed", "telegram", "tipline"}


def test_red_team_attacks_montecarlo_and_calibration(api: TestClient) -> None:
    h = login(api, "admin")
    attacks = api.get("/api/redteam/attacks", headers=h).json()
    assert len(attacks) >= 5
    r = api.post(
        "/api/redteam/attack",
        headers=h,
        json={"attack": "retype", "target": {"kind": "insider_copy", "user_code": "T-07"}},
    ).json()
    assert (
        r["attribution_held"] is True
        and r["layers_survived"]["variants"]
        and not r["layers_survived"]["qr"]
    )
    k = api.post(
        "/api/redteam/attack",
        headers=h,
        json={"attack": "answer_key", "target": {"kind": "insider_copy", "user_code": "T-07"}},
    ).json()
    assert k["attribution_held"] is False and k["matched"] == 0
    mc = api.post(
        "/api/redteam/montecarlo", headers=h, json={"attack": "paraphrase", "n": 12, "seed": 3}
    ).json()
    assert mc["top1_accuracy"] >= 0.9 and mc["false_lead_rate"] == 0
    cal = api.post("/api/redteam/calibrate", headers=h, json={"n": 40, "seed": 2}).json()
    assert cal["tau_log10"] >= 2 and cal["achieved_false_lead_rate"] <= 0.001
    assert api.get(f"/api/leaks/{r['leak_id']}/attribution", headers=h).json()["tau_log10"] in (
        cal["tau_log10"],
        r["top"] and 3.0,
    )


def test_edit_the_log_is_caught(api: TestClient) -> None:
    h = login(api, "admin")
    r = api.post(
        "/api/redteam/attack",
        headers=h,
        json={"attack": "edit_log", "target": {"kind": "insider_copy", "user_code": "T-07"}},
    ).json()
    assert r["attribution_held"] is True  # the edit was detected
    assert api.get("/api/ledger/verify", headers=h).json()["ok"] is False


def test_evidence_pack(api: TestClient, full: Session) -> None:
    import pymupdf as fitz

    lid = ingest(full, "upload", _t07_leak(full, seed=4), None)
    process_leak(full, lid)
    full.commit()
    r = api.get(f"/api/evidence/{lid}.pdf", headers=login(api, "investigator"))
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    with fitz.open(stream=io.BytesIO(r.content).read(), filetype="pdf") as d:
        text = " ".join(p.get_text() for p in d)
    assert NOTICE in " ".join(text.split())
    assert "section 63" in text and "not legal advice" in text


def test_results_page_measures_everything(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.redteam import results

    monkeypatch.setattr(
        results,
        "CHANNELS",
        [
            ("original", "Original copy", 6),
            ("retype", "Retyped", 6),
            ("answer_key", "Answer key only", 6),
        ],
    )
    h = login(api, "investigator")
    assert (
        api.post("/api/results/run", headers=h).status_code == 202
    )  # runs in the background (synchronously here)
    out = api.get("/api/results", headers=h).json()
    assert out["running"] is False and out["result"]
    r = out["result"]
    assert r["exposure"]["ours"] <= r["exposure"]["random"]
    by = {c["channel"]: c for c in r["attribution"]}
    assert by["original"]["top1_accuracy"] == 1 and by["answer_key"]["lead_rate"] == 0
    assert r["false_leads"]["false_leads"] == 0
    assert r["feed"]["accuracy"] == 1 and r["feed"]["items"] >= 6
    assert r["phoenix"]["success_rate"] == 1
    assert r["ledger"]["rate"] == 1
    seal = dict(r["sealchain"])
    assert seal.pop("trip_false_alarms")["flagged"] == 0, r["sealchain"]
    assert {"vehicle_stopped", "off_route", "tracking_lost"} <= seal.keys()
    assert all(v["rate"] == 1 for v in seal.values()), r["sealchain"]
    assert r["booklet_decode"]["rate"] >= 0.9


def test_hindi_leak_matches_the_translators_versions(full: Session) -> None:
    """T-07 translates Chemistry blocks; a leak of their Hindi copy lands on the same
    questions and versions as the English one, and T-07 still ranks first."""
    n_tr = full.scalar(select(func.count(models.Translation.id)))
    assert n_tr and n_tr > 40
    t07 = models_user(full, "T-07")
    assert full.scalar(
        select(func.count(models.Translation.id)).where(models.Translation.translated_by == t07.id)
    )
    text = str(render_copy(full, "T-07", "text", lang="hi"))
    assert "क्या" in text or "कितना" in text  # it really is Hindi
    lid = ingest(full, "upload", text, None)
    leak = process_leak(full, lid)
    assert leak.verdict and leak.verdict.label == "real"
    assert sum(m.question_id in exposure_of(full, "T-07") for m in leak.matches) >= 15
    att = attribute(full, lid)
    assert att.ranked[0].user_code == "T-07" and att.notice == NOTICE
    # guessability is scored on the English version, so Hindi is not "rarer" by accident
    assert max(m.guessability for m in leak.matches) > 0.1


def test_hindi_photo_through_ocr(full: Session) -> None:
    from app.radar import ocr

    if not ocr.has_language("hin"):
        pytest.skip("Tesseract Hindi data not installed")
    png = render_copy(full, "T-07", "png", lang="hi")
    lid = ingest(full, "upload", bytes(png), "hindi_copy.png")
    leak = process_leak(full, lid)
    assert leak.verdict and leak.verdict.label == "real"
    assert len(leak.matches) >= 4


def models_user(db: Session, code: str) -> models.User:
    u = db.scalar(select(models.User).where(models.User.code == code))
    assert u is not None
    return u


def test_engines_are_reported_in_plain_words(
    api: TestClient,
    tmp_path: object,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app.cli import main as cli
    from app.core.config import settings
    from app.radar import engines

    monkeypatch.setattr(settings, "MODELS_DIR", tmp_path)  # no weights there
    r = api.get("/api/engines", headers=login(api, "investigator")).json()
    assert (
        r["matching"]["engine"] == "tfidf"
        and r["matching"]["label"] == "Matching: local text model"
    )
    assert r["ocr"]["label"].startswith("OCR: ")
    assert cli(["models", "--check"]) == 0
    assert "Matching: local text model" in capsys.readouterr().out
    # weights alone are not enough: the package must be installed too
    (engines.model_dir() / "config.json").parent.mkdir(parents=True)
    (engines.model_dir() / "config.json").write_text("{}")
    expected = "embedding" if engines._installed("sentence_transformers") else "tfidf"
    assert engines.matching()["engine"] == expected


def test_typography_fingerprint_names_the_booklet(full: Session) -> None:
    """Booklet 7731's option indents carry its keyed pattern: read from a clean render,
    a phone photo and a page with the QR cut off. Candidates still get the same text."""
    import pymupdf as fitz
    from PIL import Image

    from app.dna import typography as enc
    from app.dna.booklets import booklet_pdf, render_booklet_page
    from app.radar import typography
    from app.redteam.artifact import Artifact
    from app.redteam.attacks.image import phone_photo

    ids = [int(i) for i in full.scalars(select(models.Booklet.id))]
    png = render_booklet_page(full, 7731, 1)
    clean = typography.decode(Image.open(io.BytesIO(png)), ids)
    assert clean is not None and clean["booklet_id"] == 7731 and clean["score"] >= 0.9
    photo = phone_photo(Artifact("image", "", image=png), random.Random(3)).image
    read = typography.decode(Image.open(io.BytesIO(photo or b"")), ids)
    assert read is None or read["booklet_id"] == 7731  # may not survive; never a wrong id
    # the QR cut off: LeakRadar still names the booklet, from the typography alone
    page = Image.open(io.BytesIO(png))
    buf = io.BytesIO()
    page.crop((0, int(page.height * 0.1), page.width, page.height)).save(buf, "PNG")
    lid = ingest(full, "upload", buf.getvalue(), "cropped.png")
    leak = process_leak(full, lid)
    assert leak.decoded.qr_valid is not True and leak.decoded.booklet_source == "typography"
    assert leak.booklet and leak.booklet.booklet_id == 7731 and leak.booklet.envelope_id == "E-4471"
    assert leak.verdict and leak.verdict.label == "real"
    # rule 6: two booklets of the same set have the same words; only the indents differ
    same_set = full.scalars(
        select(models.Booklet.id).where(models.Booklet.set_code == "C", models.Booklet.id != 7731)
    ).first()
    assert same_set is not None

    def lines(bid: int) -> list[str]:
        out = []
        with fitz.open(stream=booklet_pdf(full, bid), filetype="pdf") as d:
            for pg in d:
                for block in pg.get_text("dict")["blocks"]:
                    for ln in block.get("lines", []):
                        t = "".join(sp["text"] for sp in ln["spans"]).strip()
                        if t and t != str(bid) and not t.startswith("Centre "):
                            out.append(t)
        return out

    assert lines(7731) == lines(same_set)  # identical questions, options and order
    assert enc.code(7731) != enc.code(same_set)
