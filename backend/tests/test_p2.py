"""ExposureGuard, Risk Compiler, PaperDNA and Phoenix (P2), end to end on the seeded dataset."""

from __future__ import annotations

import time
import uuid
from collections import Counter
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import sign_qr
from app.db import models
from app.dna import bank, booklets, codebook, copies
from app.dna.loader import seed_all
from app.exposure import service as exposure
from app.main import create_app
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


def _q(db: Session, code: str) -> models.Question:
    q = db.scalar(select(models.Question).where(models.Question.code == code))
    assert q is not None
    return q


def _signed(db: Session) -> models.Paper:
    p = db.scalar(select(models.Paper).where(models.Paper.status == "signed"))
    assert p is not None
    return p


def _window() -> dict[str, str]:
    now = clock.now()
    return {"window_start": clock.iso(now), "window_end": clock.iso(now + timedelta(days=2))}


# --------------------------------------------------------------------------- bank


def test_bank_is_encrypted_and_matchable(full: Session) -> None:
    n = full.scalar(
        select(func.count(models.Question.id)).where(models.Question.is_decoy.is_(False))
    )
    d = full.scalar(
        select(func.count(models.Question.id)).where(models.Question.is_decoy.is_(True))
    )
    assert (n, d) == (114, 32)  # a Physics-only demo bank: 57 families x 2, plus decoys
    q = _q(full, "PHY-001")
    text = codebook.variants_for(full, q.id)[0].text
    assert text.encode()[:20] not in q.ciphertext  # stored encrypted, not as plain text
    corpus = bank.match_corpus(full)
    with_variants = {t.question_id for t in corpus if t.variant_index is not None}
    assert len(with_variants) == 114
    assert sum(t.is_decoy and t.lang == "en" for t in corpus) == 32
    # translators' Hindi versions are extra targets for the same questions and versions
    hi = [t for t in corpus if t.lang == "hi"]
    assert hi and {t.question_id for t in hi} <= {t.question_id for t in corpus if t.lang == "en"}
    k = len(codebook.variants_for(full, uuid.UUID(next(iter(with_variants)))))
    assert k in (2, 3)


# --------------------------------------------------------------------------- ExposureGuard


def test_cap_blocks_one_more_block_for_t07(api: TestClient, full: Session) -> None:
    h = login(api, "admin")
    r = api.post(
        "/api/assignments",
        headers=h,
        json={
            "user_code": "T-07",
            "stage": "translate",
            "subject": "Physics",
            "block_id": "PHY-B01",
            **_window(),
        },
    )
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert detail["rule"] == "exposure_cap"
    assert detail["projected_exposure_pct"] == pytest.approx(37.8)
    row = full.get(models.Assignment, uuid.UUID(detail["assignment_id"]))
    full.refresh(row)
    assert row is not None and row.status == "blocked"  # the refusal is kept on record
    ev = full.scalar(
        select(models.LedgerEvent).where(models.LedgerEvent.type == "exposure.assign_blocked")
    )
    assert ev is not None and ev.payload["rule"] == "exposure_cap"
    proj = api.get(
        "/api/assignments/projection",
        headers=h,
        params={"user_code": "T-07", "block_id": "PHY-B01"},
    ).json()
    assert (proj["current_pct"], proj["projected_pct"]) == (31.1, 37.8)


def test_role_separation_and_window_rules(api: TestClient) -> None:
    h = login(api, "admin")
    r = api.post(
        "/api/assignments",
        headers=h,
        json={
            "user_code": "S-07",
            "stage": "translate",
            "subject": "Physics",
            "block_id": "PHY-B13",
            **_window(),
        },
    )
    assert r.status_code == 409 and r.json()["detail"]["rule"] == "role_separation"
    r = api.post(
        "/api/assignments",
        headers=h,
        json={
            "user_code": "T-01",
            "stage": "translate",
            "subject": "Physics",
            "block_id": "PHY-B01",
            **_window(),
        },
    )
    assert r.status_code == 409 and r.json()["detail"]["rule"] == "window_overlap"
    r = api.post(
        "/api/assignments",
        headers=h,
        json={
            "user_code": "P-01",
            "stage": "print",
            "subject": "Physics",
            "block_id": "PHY-B10",
            **_window(),
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["assignment"]["status"] == "active"
    assert r.json()["projected_exposure_pct"] == pytest.approx(6.7)
    assert api.post("/api/assignments", headers=login(api, "official"), json={}).status_code in (
        403,
        422,
    )


def test_workspace_access_log_and_overlay(api: TestClient, full: Session) -> None:
    h = login(api, "translator", "T-07")
    s = api.post("/api/sessions/start", headers=h, json={"device_label": "t-07-desk"}).json()
    ws = api.get("/api/workspace", headers=h, params={"session_id": s["session_id"]}).json()
    assert ws["window_open"] is True
    # 4 blocks x 6 questions + 1 block x 4 + 2 decoys; nothing marks the decoys
    assert len(ws["questions"]) == 30
    assert "T-07" in ws["overlay_text"] and s["token"][:8] in ws["overlay_text"]
    mine = ws["questions"][0]["question_id"]
    r = api.post(
        "/api/access",
        headers=h,
        json={
            "session_id": s["session_id"],
            "question_id": mine,
            "action": "translate",
            "dwell_ms": 4000,
        },
    )
    assert r.json()["allowed"] is True
    other = str(
        full.scalar(select(models.Question.id).where(models.Question.block_id == "PHY-B01"))
    )  # T-01's block, not T-07's
    r = api.post(
        "/api/access",
        headers=h,
        json={"session_id": s["session_id"], "question_id": other, "action": "view"},
    )
    assert r.json() == {
        "allowed": False,
        "event_id": r.json()["event_id"],
        "reason": "outside assigned blocks or time window",
    }
    r = api.post(
        "/api/access",
        headers=h,
        json={"session_id": s["session_id"], "question_id": mine, "action": "export_attempt"},
    )
    assert r.json()["allowed"] is False
    # setters' windows closed days ago: nothing is shown
    h2 = login(api, "setter", "S-02")
    s2 = api.post("/api/sessions/start", headers=h2, json={"device_label": "s-02-desk"}).json()
    ws2 = api.get("/api/workspace", headers=h2, params={"session_id": s2["session_id"]}).json()
    assert ws2["window_open"] is False and ws2["questions"] == []


def test_rough_sheets_and_behaviour(api: TestClient, full: Session) -> None:
    seeded_alert = full.scalar(
        select(models.Alert).where(models.Alert.kind == "rough_sheet_mismatch")
    )
    assert seeded_alert is not None and "T-07" in seeded_alert.message
    h = login(api, "official")
    serials = api.post(
        "/api/rough-sheets/issue", headers=h, json={"user_code": "T-02", "count": 3}
    ).json()["serials"]
    r = api.post(
        "/api/rough-sheets/return", headers=h, json={"user_code": "T-02", "serials": serials[:2]}
    ).json()
    assert (
        r["returned"] == 2
        and r["missing"] == [serials[2]]
        and r["alert"]["kind"] == "rough_sheet_mismatch"
    )
    scores = api.get("/api/behaviour/scores", headers=login(api, "investigator")).json()
    assert scores[0]["user_code"] == "T-07" and scores[0]["score_0_1"] > 0.8
    t07 = scores[0]["features"]
    assert t07["out_of_scope"] >= 3 and t07["export_attempts"] >= 1 and t07["dwell_ratio"] > 1.5
    assert all(0 <= s["score_0_1"] <= 1 for s in scores)


def test_matrix_and_graph(api: TestClient, full: Session) -> None:
    h = login(api, "investigator")
    m = api.get(
        "/api/exposure/matrix", headers=h, params={"paper_id": str(_signed(full).id)}
    ).json()
    assert len(m["seen"]["T-07"]) == 30 and max(m["paper_share"].values()) <= 35
    g = api.get("/api/exposure/graph", headers=h, params={"user_code": "T-07"}).json()
    types = Counter(n["type"] for n in g["nodes"])
    assert (
        types["person"] == 1
        and types["question"] == 30
        and types["session"] > 3
        and types["device"] >= 1
    )
    assert all(e["source"] and e["target"] for e in g["edges"])


# --------------------------------------------------------------------------- Risk Compiler


def test_compile_meets_every_rule(api: TestClient, full: Session) -> None:
    h = login(api, "admin")
    t0 = time.perf_counter()
    r = api.post("/api/papers/compile", headers=h, json={"time_limit_s": 10})
    assert r.status_code == 200, r.text
    assert time.perf_counter() - t0 < 10
    out = r.json()
    ids = [uuid.UUID(i) for i in out["paper"]["question_ids"]]
    qs = list(full.scalars(select(models.Question).where(models.Question.id.in_(ids))))
    assert len(qs) == 45
    assert Counter(q.subject for q in qs) == {"Physics": 45}
    assert max(Counter(q.topic for q in qs).values()) <= 3  # topic balance
    assert len({q.family_id for q in qs}) == 45
    assert not any(q.is_decoy for q in qs)
    assert 2.0 <= sum(q.difficulty for q in qs) / 45 <= 2.6
    worst = out["paper"]["worst_exposure_pct"]
    assert worst <= 35 and worst == max(u["exposure_pct"] for u in out["per_user"])
    assert worst <= out["baselines"]["random"]["worst_exposure_pct"]
    assert worst < out["baselines"]["normal"]["worst_exposure_pct"]
    assert out["paper"]["status"] == "draft"


def test_two_officials_sign_and_supersede(api: TestClient, full: Session) -> None:
    old = _signed(full)
    pid = api.post("/api/papers/compile", headers=login(api, "admin"), json={}).json()["paper"][
        "id"
    ]
    o1, o2 = login(api, "official", "O-01"), login(api, "official", "O-02")
    r = api.post(f"/api/papers/{pid}/approve", headers=o1, json={"decision": "approve"})
    assert r.json()["paper"]["status"] == "draft" and len(r.json()["approvals"]) == 1
    assert (
        api.post(f"/api/papers/{pid}/approve", headers=o1, json={"decision": "approve"}).status_code
        == 409
    )
    r = api.post(f"/api/papers/{pid}/approve", headers=o2, json={"decision": "approve"})
    assert r.json()["paper"]["status"] == "signed" and r.json()["paper"]["signed_hash"]
    full.expire_all()
    assert full.get(models.Paper, old.id).status == "revoked"  # type: ignore[union-attr]
    types = list(
        full.scalars(select(models.LedgerEvent.type).where(models.LedgerEvent.object_id == pid))
    )
    assert types == ["compiler.compile", "compiler.approve", "compiler.approve", "compiler.sign"]
    detail = api.get(f"/api/papers/{pid}", headers=o1).json()
    assert len(detail["questions"]) == 45 and len(detail["approvals"]) == 2


# --------------------------------------------------------------------------- PaperDNA


def test_codewords_differ_and_copies_hide_decoys(full: Session) -> None:
    book = codebook.codebook(full)
    pos = codebook.positions(full)
    words = {u: {q: v for q, (v, _) in e.items() if q in pos} for u, e in book.items()}
    users = sorted(words)
    assert len(users) == 16  # 10 setters, 4 translators, 2 printers
    assert min(codebook.hamming(words[a], words[b]) for a in users for b in users if a < b) >= 8
    text = copies.render_copy(full, "T-07", "text")
    assert isinstance(text, str) and text.count("(A)") == 30
    decoys = list(full.scalars(select(models.Question).where(models.Question.is_decoy.is_(True))))
    t07 = [d for d in decoys if codebook.decoy_owner(full, d.id) == "T-07"]
    assert len(t07) == 2
    for d in decoys:
        content = codebook.variants_for(full, d.id)[0].text
        assert (content in text) == (d in t07)  # only T-07's own decoys are in T-07's copy
    pdf = copies.render_copy(full, "T-07", "pdf")
    png = copies.render_copy(full, "T-07", "png")
    assert isinstance(pdf, bytes) and pdf[:4] == b"%PDF"
    assert isinstance(png, bytes) and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_two_copies_look_alike_but_carry_different_dna(api: TestClient) -> None:
    r = api.get(
        "/api/copies/compare", headers=login(api, "admin"), params={"a": "S-07", "b": "T-07"}
    ).json()
    assert r["shared"] == 6  # PHY-B14: S-07 wrote it, T-07 translates it
    assert r["differing_positions"] >= 2
    me = login(api, "translator", "T-07")
    assert api.get("/api/copies/T-07", headers=me).status_code == 200
    assert api.get("/api/copies/S-02", headers=me).status_code == 403


def test_booklets_story_qr_and_same_questions(api: TestClient, full: Session) -> None:
    b = booklets.lookup_booklet(full, 7731)
    assert b is not None
    assert (b.envelope_id, b.set_code, b.room, b.centre_id) == ("E-4471", "C", "4", "C212")
    paper = _signed(full)
    assert booklets.booklet_count(full, paper.id) == 900
    h = login(api, "investigator")
    good = api.post(
        "/api/booklets/verify-qr", headers=h, json={"qr_payload": sign_qr("7731")}
    ).json()
    assert good == {"valid": True, "booklet_id": 7731}
    forged = sign_qr("7731")[:-2] + ("AA" if not sign_qr("7731").endswith("AA") else "BB")
    assert (
        api.post("/api/booklets/verify-qr", headers=h, json={"qr_payload": forged}).json()["valid"]
        is False
    )
    sets = {s: [q.id for q, _ in booklets.set_order(full, paper, s)] for s in booklets.SETS}
    assert all(set(v) == set(sets["A"]) for v in sets.values())  # same questions, different order
    assert sets["A"] != sets["C"]
    png = api.get("/api/booklets/7731/page/1.png", headers=h)
    assert png.status_code == 200 and png.content[:4] == b"\x89PNG"
    assert api.get("/api/booklets/7731", headers=h).json()["centre_name"].startswith("Centre 212")


# --------------------------------------------------------------------------- Phoenix


def test_quarantine_rebuild_never_reuses_quarantined(api: TestClient, full: Session) -> None:
    paper = _signed(full)
    leaked = paper.question_ids[:3]
    h = login(api, "admin")
    q = api.post(
        "/api/phoenix/quarantine",
        headers=login(api, "investigator"),
        json={"question_ids": leaked, "include_family": True, "reason": "Found in a leak"},
    ).json()
    assert len(q["families"]) == 3 and len(q["quarantined"]) >= 3
    r = api.post(f"/api/phoenix/rebuild/{paper.id}", headers=h, json={}).json()
    new = r["new_paper"]
    assert new and new["status"] == "draft"
    assert not set(new["question_ids"]) & set(q["quarantined"])
    assert set(leaked) <= set(r["diff"]["removed"]) and len(r["diff"]["added"]) == len(
        r["diff"]["removed"]
    )
    assert r["diff"]["kept"] == 42  # unaffected questions stay
    assert r["blueprint_check"]["ok"] is True
    assert r["advisor"]["recommendation"] == "replace"
    events = list(
        full.scalars(
            select(models.LedgerEvent.type).where(models.LedgerEvent.type.like("phoenix.%"))
        )
    )
    assert events.count("phoenix.rebuild") == 1 and events.count("phoenix.quarantine") == len(
        q["quarantined"]
    )


def test_postpone_when_no_fair_rebuild(api: TestClient, full: Session) -> None:
    paper = _signed(full)
    qs = list(full.scalars(select(models.Question).where(models.Question.is_decoy.is_(False))))
    families = sorted({q.family_id for q in qs})
    keep = set(families[:40])  # leave 40 families: a 45-question paper is impossible
    gone = [str(q.id) for q in qs if q.family_id not in keep]
    api.post(
        "/api/phoenix/quarantine",
        headers=login(api, "admin"),
        json={"question_ids": gone, "include_family": False, "reason": "Mass leak drill"},
    )
    r = api.post(f"/api/phoenix/rebuild/{paper.id}", headers=login(api, "admin"), json={}).json()
    assert r["new_paper"] is None
    assert r["advisor"]["recommendation"] == "postpone"
    assert r["blueprint_check"]["ok"] is False


def test_summary_reports_worst_exposure(api: TestClient) -> None:
    s = api.get("/api/summary", headers=login(api, "admin")).json()
    assert s["worst_exposure_pct"] is not None and s["worst_exposure_pct"] <= 35


def test_exposure_sets_contract(full: Session) -> None:
    sets = exposure.exposure_sets(full)
    assert set(sets) >= {"T-07", "S-02", "S-10", "T-05", "P-01"}
    assert all(isinstance(q, uuid.UUID) for q in sets["T-07"])


# --------------------------------------------------------------------------- name reveal


def test_name_reveal_needs_two_officials(api: TestClient, full: Session) -> None:
    inv = login(api, "investigator")
    r = api.post(
        "/api/reveals",
        headers=inv,
        json={"user_code": "T-07", "reason": "Top lead on a handwritten leak"},
    )
    assert r.status_code == 201 and r.json()["status"] == "pending"
    rid = r.json()["id"]
    assert (
        api.post(
            "/api/reveals",
            headers=inv,
            json={"user_code": "T-07", "reason": "Second request for the same code"},
        ).status_code
        == 409
    )
    assert api.get(f"/api/reveals/{rid}/identity", headers=inv).status_code == 409  # not approved
    assert (
        api.post(
            f"/api/reveals/{rid}/decide", headers=inv, json={"decision": "approve"}
        ).status_code
        == 403
    )
    o1, o2 = login(api, "official", "O-01"), login(api, "official", "O-02")
    assert (
        api.post(f"/api/reveals/{rid}/decide", headers=o1, json={"decision": "approve"}).json()[
            "status"
        ]
        == "pending"
    )
    assert (
        api.post(f"/api/reveals/{rid}/decide", headers=o1, json={"decision": "approve"}).status_code
        == 409
    )
    assert (
        api.post(f"/api/reveals/{rid}/decide", headers=o2, json={"decision": "approve"}).json()[
            "status"
        ]
        == "approved"
    )
    who = api.get(f"/api/reveals/{rid}/identity", headers=inv).json()
    assert (
        who["user_code"] == "T-07"
        and who["staff_id"].startswith("SR-")
        and "synthetic" in who["name"]
    )
    types = list(
        full.scalars(
            select(models.LedgerEvent.type)
            .where(models.LedgerEvent.object_id == rid)
            .order_by(models.LedgerEvent.seq)
        )
    )
    assert types == [
        "privacy.reveal_request",
        "privacy.reveal_decide",
        "privacy.reveal_decide",
        "privacy.reveal_granted",
        "privacy.reveal_view",
    ]
    ident = full.scalar(select(models.Identity))
    assert ident is not None and b"SR-" not in ident.ciphertext  # encrypted at rest
    # one rejection closes a request
    r2 = api.post(
        "/api/reveals",
        headers=inv,
        json={"user_code": "S-05", "reason": "Night sessions look unusual"},
    ).json()
    assert (
        api.post(f"/api/reveals/{r2['id']}/decide", headers=o1, json={"decision": "reject"}).json()[
            "status"
        ]
        == "rejected"
    )


# --------------------------------------------------------------------------- expert sign-off


def test_unsigned_versions_carry_no_weight_until_the_setter_signs(
    api: TestClient, full: Session
) -> None:
    from app.dna.codebook import positions

    before = len(positions(full))
    counts = api.get("/api/signoff/counts", headers=login(api, "admin")).json()
    pending = counts["pending"]
    assert pending >= 8 and counts["signed_off"] == before == counts["variant_questions"] - pending
    m02 = login(api, "setter", "S-02")  # setters sign off the versions of what they wrote
    queue = api.get("/api/signoff", headers=m02).json()
    assert queue and all(q["subject"] == "Physics" for q in queue)
    assert all(len(q["versions"]) >= 2 for q in queue)
    item = queue[0]
    r = api.post(f"/api/signoff/{item['question_id']}", headers=m02, json={"decision": "revise"})
    assert r.status_code == 409  # a revision needs a note
    api.post(
        f"/api/signoff/{item['question_id']}",
        headers=m02,
        json={"decision": "revise", "note": "Version 2 is harder"},
    )
    assert api.get("/api/signoff", headers=m02).json()[0]["notes"] == ["Version 2 is harder"]
    r = api.post(f"/api/signoff/{item['question_id']}", headers=m02, json={"decision": "approve"})
    assert r.json()["pending"] == pending - 1
    # a setter cannot sign off someone else's question
    other = api.get("/api/signoff", headers=login(api, "setter", "S-03")).json()[0]
    assert (
        api.post(
            f"/api/signoff/{other['question_id']}", headers=m02, json={"decision": "approve"}
        ).status_code
        == 409
    )
    full.expire_all()
    assert len(positions(full)) == before + 1
    # the codebook only uses signed-off versions once regenerated
    out = api.post("/api/codebook/generate", headers=login(api, "admin"), json={}).json()
    assert out["positions"] == before + 1


# --------------------------------------------------------------------------- approver card


def test_approvers_judge_by_numbers_only(api: TestClient, full: Session) -> None:
    """The two approvers see a card of checks, never question text; only they may
    approve, and a failing check blocks approval."""
    pid = api.post("/api/papers/compile", headers=login(api, "admin"), json={}).json()["paper"][
        "id"
    ]
    o1 = login(api, "official", "O-01")
    d = api.get(f"/api/papers/{pid}", headers=o1).json()
    card = d["card"]
    assert card["all_ok"] is True and card["question_text_shown"] is False
    assert card["approvers"] == ["O-01", "O-02"]
    assert {c["key"] for c in card["checks"]} >= {"length", "topics", "difficulty", "exposure"}
    assert "text" not in d["questions"][0] and "options" not in d["questions"][0]
    # a centre official is not an approver
    r = api.post(
        f"/api/papers/{pid}/approve",
        headers=login(api, "official", "O-03"),
        json={"decision": "approve"},
    )
    assert (
        r.status_code == 409 and "not one of the paper approvers" in r.json()["detail"]["message"]
    )
    # quarantine one of its questions: the card fails and approval is refused
    api.post(
        "/api/phoenix/quarantine",
        headers=login(api, "investigator"),
        json={"question_ids": [d["questions"][0]["question_id"]], "include_family": False,
              "reason": "Drill"},
    )  # fmt: skip
    card = api.get(f"/api/papers/{pid}", headers=o1).json()["card"]
    assert card["all_ok"] is False
    r = api.post(f"/api/papers/{pid}/approve", headers=o1, json={"decision": "approve"})
    assert r.status_code == 409 and "No quarantined questions" in r.json()["detail"]["message"]
