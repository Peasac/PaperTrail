"""Risk Compiler service (module 2). Owner: P2."""

from __future__ import annotations

import json
import uuid
from collections import Counter
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ledger
from app.compiler import model
from app.compiler import schemas as cs
from app.core import clock, schemas
from app.core.config import settings
from app.core.security import sha256_hex
from app.db import models
from app.exposure.service import exposure_sets, paper_shares, users_by_id

APPROVALS_NEEDED = 2


class NoFairPaper(Exception):
    """No paper meets every rule (blueprint, band, families, quarantine and the cap)."""


def demo_exam(db: Session) -> models.Exam:
    exam = db.scalar(select(models.Exam).order_by(models.Exam.starts_at).limit(1))
    if exam is None:
        raise LookupError("no exam; run the seed first")
    return exam


def quarantined_ids(db: Session) -> set[uuid.UUID]:
    return set(db.scalars(select(models.Quarantine.question_id)))


NEW_DAYS = 30  # "written this cycle"


def items(db: Session) -> list[model.Item]:
    """Every eligible question: decoys never are, and only blocks an approver has
    received (handoff receipts) enter the pool."""
    from app.handoff.service import ready_blocks

    out = []
    ready = ready_blocks(db)
    cutoff = clock.to_utc(clock.now()).timestamp() - NEW_DAYS * 86400
    for q in db.scalars(
        select(models.Question)
        .where(models.Question.is_decoy.is_(False), models.Question.block_id.in_(ready))
        .order_by(models.Question.code)
    ):
        out.append(
            model.Item(
                id=str(q.id),
                subject=q.subject,
                topic=q.topic,
                family=q.family_id,
                difficulty=q.difficulty,
                marks=q.marks,
                fresh=clock.to_utc(q.created_at).timestamp(),
                new=clock.to_utc(q.created_at).timestamp() >= cutoff,
            )
        )
    return out


def _exposure_str(db: Session) -> dict[str, set[str]]:
    return {code: {str(q) for q in qs} for code, qs in exposure_sets(db).items()}


def paper_schema(db: Session, p: models.Paper) -> schemas.Paper:
    users = users_by_id(db)
    return schemas.Paper(
        id=str(p.id),
        exam_id=str(p.exam_id),
        version=p.version,
        status=p.status,  # type: ignore[arg-type]
        status_label=schemas.PAPER_STATUS_LABELS[p.status],
        question_ids=list(p.question_ids),
        worst_exposure_pct=p.worst_exposure_pct,
        worst_user_code=users[p.worst_user_id].code if p.worst_user_id in users else None,
        signed_hash=p.signed_hash,
        created_at=p.created_at,
    )


def per_user(db: Session, p: models.Paper) -> list[cs.UserShare]:
    users = {u.code: u for u in users_by_id(db).values()}
    shares = paper_shares(db, p)
    return sorted(
        (cs.UserShare(user_code=c, role=users[c].role, exposure_pct=v) for c, v in shares.items()),
        key=lambda s: (-s.exposure_pct, s.user_code),
    )


def spec_from(body: cs.CompileIn, db: Session, pin: set[str] | None = None) -> model.Spec:
    excl = {str(q) for q in body.exclusions} | {str(q) for q in quarantined_ids(db)}
    return model.Spec(
        n=body.n_questions,
        blueprint={s: (int(r.min), int(r.max)) for s, r in body.blueprint.items()},
        difficulty=(body.difficulty.min, body.difficulty.max),
        cap_pct=body.cap_pct,
        min_new=round(body.n_questions * body.new_min_pct / 100),
        exclude=excl,
        pin=pin or set(),
        time_limit_s=body.time_limit_s,
    )


def new_paper(
    db: Session,
    actor: models.User | None,
    exam: models.Exam,
    result: model.Result,
    parent: models.Paper | None,
    params: dict[str, Any],
    event: str = "compiler.compile",
) -> models.Paper:
    version = (
        int(
            db.scalar(select(func.max(models.Paper.version)).where(models.Paper.exam_id == exam.id))
            or 0
        )
        + 1
    )
    p = models.Paper(
        exam_id=exam.id,
        version=version,
        status="draft",
        question_ids=result.chosen,
        parent_paper_id=parent.id if parent else None,
        created_at=clock.now(),
    )
    db.add(p)
    db.flush()
    shares = paper_shares(db, p)
    worst_code = max(shares, key=lambda c: (shares[c], c)) if shares else None
    p.worst_exposure_pct = shares.get(worst_code, 0.0) if worst_code else 0.0
    by_code = {u.code: u for u in users_by_id(db).values()}
    p.worst_user_id = by_code[worst_code].id if worst_code and shares[worst_code] > 0 else None
    ledger.append(
        db,
        actor.id if actor else None,
        event,
        "paper",
        str(p.id),
        {
            "version": version,
            "n": len(result.chosen),
            "worst_exposure_pct": p.worst_exposure_pct,
            "solve_ms": result.solve_ms,
            "parent_paper_id": str(parent.id) if parent else None,
            **params,
        },
    )
    return p


def compile_paper(
    db: Session, actor: models.User | None, body: cs.CompileIn
) -> tuple[models.Paper, model.Result, dict[str, Any]]:
    exam = db.get(models.Exam, body.exam_id) if body.exam_id else demo_exam(db)
    if exam is None:
        raise LookupError("no such exam")
    its = items(db)
    exposure = _exposure_str(db)
    spec = spec_from(body, db)
    result = model.solve(its, exposure, spec)
    if result is None:
        raise NoFairPaper(
            f"No paper meets the blueprint, difficulty band and the {body.cap_pct}% cap with the "
            "questions still available."
        )
    pool = [it for it in its if it.id not in spec.exclude]
    baselines = {
        "random": model.random_baseline(pool, exposure, spec),
        "normal": model.normal_baseline(pool, exposure, spec),
    }
    params = {
        "cap_pct": body.cap_pct,
        "new_min_pct": body.new_min_pct,
        "difficulty": [body.difficulty.min, body.difficulty.max],
        "baseline_random": baselines["random"]["worst_exposure_pct"],
        "baseline_normal": baselines["normal"]["worst_exposure_pct"],
    }
    p = new_paper(db, actor, exam, result, None, params)
    return p, result, baselines


def list_papers(db: Session, exam_id: uuid.UUID | None = None) -> list[models.Paper]:
    q = select(models.Paper).order_by(models.Paper.version.desc())
    if exam_id:
        q = q.where(models.Paper.exam_id == exam_id)
    return list(db.scalars(q))


def approvals(db: Session, p: models.Paper) -> list[cs.ApprovalRow]:
    users = users_by_id(db)
    rows = db.scalars(
        select(models.Approval)
        .where(models.Approval.object_type == "paper", models.Approval.object_id == str(p.id))
        .order_by(models.Approval.at)
    )
    return [
        cs.ApprovalRow(
            approver_code=users[a.approver_id].code, decision=a.decision, note=a.note, at=a.at
        )
        for a in rows
    ]  # type: ignore[arg-type]


def detail(db: Session, p: models.Paper) -> cs.PaperDetail:
    qmap = {
        str(q.id): q
        for q in db.scalars(
            select(models.Question).where(
                models.Question.id.in_([uuid.UUID(i) for i in p.question_ids])
            )
        )
    }
    quar = {str(q) for q in quarantined_ids(db)}
    order = {"Physics": 0, "Chemistry": 1, "Biology": 2}
    qs = sorted(
        (
            cs.PaperQuestion(
                question_id=i,
                code=qmap[i].code,
                subject=qmap[i].subject,
                topic=qmap[i].topic,
                difficulty=qmap[i].difficulty,
                marks=qmap[i].marks,
                family_id=qmap[i].family_id,
                quarantined=i in quar,
            )
            for i in p.question_ids
        ),
        key=lambda q: (order.get(q.subject, 9), q.code),
    )
    base = paper_schema(db, p)
    ev = db.scalar(
        select(models.LedgerEvent)
        .where(
            models.LedgerEvent.object_id == str(p.id),
            models.LedgerEvent.type.in_(("compiler.compile", "phoenix.rebuild")),
        )
        .limit(1)
    )
    payload = ev.payload if ev is not None else {}
    baselines = {
        k.removeprefix("baseline_"): float(v)
        for k, v in payload.items()
        if k.startswith("baseline_") and v is not None
    }
    cutoff = clock.to_utc(clock.now()).timestamp() - NEW_DAYS * 86400
    fresh = sum(1 for i in p.question_ids if clock.to_utc(qmap[i].created_at).timestamp() >= cutoff)
    return cs.PaperDetail(
        card=approval_card(db, p, [qmap[i] for i in p.question_ids], quar),
        baselines=baselines,
        new_share_pct=round(100 * fresh / max(len(p.question_ids), 1), 1),
        **base.model_dump(),
        questions=qs,
        approvals=approvals(db, p),
        parent_paper_id=str(p.parent_paper_id) if p.parent_paper_id else None,
        per_user=per_user(db, p),
    )


class ApprovalError(Exception):
    pass


PAPER_LENGTH = 45
TOPIC_MAX = 3
BAND = (2.0, 2.6)


def approval_card(
    db: Session,
    p: models.Paper,
    qs: list[models.Question] | None = None,
    quar: set[str] | None = None,
) -> cs.ApprovalCard:
    """The approvers' sign-off card: topic balance, difficulty, families, quarantine and the
    worst insider exposure, each pass or fail. Built from codes and numbers only."""
    if qs is None:
        qs = list(
            db.scalars(
                select(models.Question).where(
                    models.Question.id.in_([uuid.UUID(i) for i in p.question_ids])
                )
            )
        )
    if quar is None:
        quar = {str(q) for q in quarantined_ids(db)}
    n = len(qs)
    per_topic = Counter(q.topic for q in qs)
    worst_topic = max(per_topic.values(), default=0)
    avg = sum(q.difficulty for q in qs) / max(n, 1)
    fams = len({q.family_id for q in qs})
    on_quar = sum(1 for q in qs if str(q.id) in quar)
    worst = p.worst_exposure_pct
    cap = settings.EXPOSURE_CAP_PCT
    checks = [
        cs.CardCheck(
            key="length",
            label="Paper length",
            ok=n == PAPER_LENGTH,
            value=f"{n} questions, {sum(q.marks for q in qs)} marks",
        ),
        cs.CardCheck(
            key="topics",
            label="Topic balance",
            ok=worst_topic <= TOPIC_MAX,
            value=f"{len(per_topic)} topics, at most {worst_topic} from one (limit {TOPIC_MAX})",
        ),
        cs.CardCheck(
            key="difficulty",
            label="Difficulty band",
            ok=BAND[0] <= avg <= BAND[1],
            value=f"average {avg:.2f} (allowed {BAND[0]}-{BAND[1]})",
        ),
        cs.CardCheck(
            key="families",
            label="One question per family",
            ok=fams == n,
            value=f"{fams} families for {n} questions",
        ),
        cs.CardCheck(
            key="quarantine",
            label="No quarantined questions",
            ok=on_quar == 0,
            value=f"{on_quar} quarantined on the paper",
        ),
        cs.CardCheck(
            key="exposure",
            label="Worst insider exposure",
            ok=worst is not None and worst <= cap,
            value=f"{worst:.1f}% (cap {cap:g}%)" if worst is not None else "not computed",
        ),
    ]
    printed = db.scalar(
        select(models.LedgerEvent.at).where(
            models.LedgerEvent.type == "dna.booklets",
            models.LedgerEvent.object_id == str(p.id),
        )
    )
    content = (
        f"Sealed: {n} questions, each encrypted with its own key. The full paper is put "
        "together only inside the print job."
        if printed is None
        else f"Opened once, by the print job (ledger event dna.booklets at "
        f"{clock.to_utc(printed):%Y-%m-%d %H:%M} UTC). Nobody else has read the full paper."
    )
    return cs.ApprovalCard(
        content=content,
        checks=checks,
        all_ok=all(c.ok for c in checks),
        cap_pct=cap,
        approvers=sorted(settings.paper_approvers),
    )


def approve(
    db: Session, actor: models.User, paper_id: uuid.UUID, decision: str, note: str | None
) -> models.Paper:
    p = db.get(models.Paper, paper_id)
    if p is None:
        raise LookupError("no such paper")
    if p.status != "draft":
        raise ApprovalError(f"Paper v{p.version} is {p.status}; only drafts take approvals.")
    if actor.code not in settings.paper_approvers:
        raise ApprovalError(
            f"{actor.code} is not one of the paper approvers "
            f"({', '.join(sorted(settings.paper_approvers))})."
        )
    if decision == "approve":
        card = approval_card(db, p)
        failing = [c.label for c in card.checks if not c.ok]
        if failing:
            raise ApprovalError("The approval card has failing checks: " + ", ".join(failing))
    exists = db.scalar(
        select(models.Approval).where(
            models.Approval.object_type == "paper",
            models.Approval.object_id == str(p.id),
            models.Approval.approver_id == actor.id,
        )
    )
    if exists:
        raise ApprovalError(
            f"{actor.code} has already recorded a decision on v{p.version}; "
            "a second official must approve."
        )
    db.add(
        models.Approval(
            object_type="paper",
            object_id=str(p.id),
            approver_id=actor.id,
            decision=decision,
            note=note,
            at=clock.now(),
        )
    )
    db.flush()
    ledger.append(
        db,
        actor.id,
        "compiler.approve",
        "paper",
        str(p.id),
        {"decision": decision, "version": p.version},
    )
    yes = db.scalar(
        select(func.count(models.Approval.id)).where(
            models.Approval.object_type == "paper",
            models.Approval.object_id == str(p.id),
            models.Approval.decision == "approve",
        )
    )
    if decision == "approve" and (yes or 0) >= APPROVALS_NEEDED:
        sign(db, actor, p)
    return p


def sign(db: Session, actor: models.User | None, p: models.Paper) -> None:
    body = json.dumps(
        {"exam_id": str(p.exam_id), "version": p.version, "question_ids": sorted(p.question_ids)},
        sort_keys=True,
    )
    p.signed_hash = sha256_hex(body.encode())
    p.status = "signed"
    ledger.append(
        db,
        actor.id if actor else None,
        "compiler.sign",
        "paper",
        str(p.id),
        {"version": p.version, "signed_hash": p.signed_hash},
    )
    # one signed version per exam: the new one supersedes the old
    for old in db.scalars(
        select(models.Paper).where(
            models.Paper.exam_id == p.exam_id,
            models.Paper.status == "signed",
            models.Paper.id != p.id,
        )
    ):
        old.status = "revoked"
        ledger.append(
            db,
            actor.id if actor else None,
            "compiler.revoke",
            "paper",
            str(old.id),
            {"version": old.version, "superseded_by": str(p.id)},
        )


def signed_paper(db: Session, exam_id: uuid.UUID | None = None) -> models.Paper | None:
    q = (
        select(models.Paper)
        .where(models.Paper.status == "signed")
        .order_by(models.Paper.version.desc())
    )
    if exam_id:
        q = q.where(models.Paper.exam_id == exam_id)
    return db.scalar(q.limit(1))
