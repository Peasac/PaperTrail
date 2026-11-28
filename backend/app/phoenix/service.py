"""Phoenix (module 7). Owner: P2.

Quarantine leaked questions with their whole families, rebuild the paper through
the Risk Compiler (keeping every unaffected question where possible, so the diff
is small), check the blueprint, and advise on scope. A rebuilt paper is a draft
until two officials approve it; signing it revokes the old version.
"""

from __future__ import annotations

import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ledger
from app.compiler import model
from app.compiler import service as compiler
from app.core import clock
from app.core.config import settings
from app.db import models
from app.exposure.service import exposure_sets
from app.phoenix import schemas as ps

# The demo paper's rules (kept in one place so a rebuild checks the same blueprint).
DEFAULT_BAND = (2.0, 2.6)
SPREAD_SCORE = {"one_centre": 0.2, "several_centres": 0.55, "national": 1.0}


def quarantine(
    db: Session, question_ids: list[uuid.UUID], reason: str, leak_id: uuid.UUID | None
) -> list[uuid.UUID]:
    """Quarantine these questions and their whole families. Returns every quarantined id.
    Writes `phoenix.quarantine` ledger events."""
    ids, _ = quarantine_with(db, None, question_ids, True, reason, leak_id)
    return ids


def quarantine_with(
    db: Session,
    actor: models.User | None,
    question_ids: list[uuid.UUID],
    include_family: bool,
    reason: str,
    leak_id: uuid.UUID | None,
) -> tuple[list[uuid.UUID], list[str]]:
    qs = list(db.scalars(select(models.Question).where(models.Question.id.in_(question_ids))))
    if len(qs) != len(set(question_ids)):
        raise LookupError("unknown question id")
    families = sorted({q.family_id for q in qs})
    if include_family:
        qs = list(
            db.scalars(select(models.Question).where(models.Question.family_id.in_(families)))
        )
    already = set(db.scalars(select(models.Quarantine.question_id)))
    out: list[uuid.UUID] = []
    for q in sorted(qs, key=lambda q: q.code):
        out.append(q.id)
        if q.id in already:
            continue
        db.add(
            models.Quarantine(
                question_id=q.id,
                family_id=q.family_id,
                reason=reason,
                leak_id=leak_id,
                by_user_id=actor.id if actor else None,
                at=clock.now(),
            )
        )
        db.flush()
        ledger.append(
            db,
            actor.id if actor else None,
            "phoenix.quarantine",
            "question",
            str(q.id),
            {"family_id": q.family_id, "leak_id": str(leak_id) if leak_id else None},
        )
    return out, families


def list_quarantine(db: Session) -> list[ps.QuarantineRow]:
    signed = compiler.signed_paper(db)
    on_paper = set(signed.question_ids) if signed else set()
    qinfo = {q.id: q for q in db.scalars(select(models.Question))}
    rows = db.scalars(
        select(models.Quarantine).order_by(models.Quarantine.at.desc(), models.Quarantine.family_id)
    )
    return [
        ps.QuarantineRow(
            question_id=str(r.question_id),
            code=qinfo[r.question_id].code,
            family_id=r.family_id,
            subject=qinfo[r.question_id].subject,
            reason=r.reason,
            leak_id=str(r.leak_id) if r.leak_id else None,
            on_signed_paper=str(r.question_id) in on_paper,
            at=r.at,
        )
        for r in rows
    ]


def _spec_like(db: Session, old: models.Paper) -> model.Spec:
    qs = list(
        db.scalars(
            select(models.Question).where(
                models.Question.id.in_([uuid.UUID(i) for i in old.question_ids])
            )
        )
    )
    counts = Counter(q.subject for q in qs)
    quar = {str(q) for q in db.scalars(select(models.Quarantine.question_id))}
    return model.Spec(
        n=len(qs),
        blueprint={s: (c, c) for s, c in counts.items()},
        difficulty=DEFAULT_BAND,
        cap_pct=settings.EXPOSURE_CAP_PCT,
        min_new=round(len(qs) * 0.3),
        exclude=quar,
        time_limit_s=10,
    )


def blueprint_check(
    db: Session, chosen: list[str], spec: model.Spec, worst_pct: float | None
) -> ps.BlueprintCheck:
    qs = list(
        db.scalars(
            select(models.Question).where(models.Question.id.in_([uuid.UUID(i) for i in chosen]))
        )
    )
    counts = Counter(q.subject for q in qs)
    fams = Counter(q.family_id for q in qs)
    avg = sum(q.difficulty for q in qs) / max(len(qs), 1)
    quar = spec.exclude & set(chosen)
    rows = [ps.CheckRow(rule="Paper length", ok=len(qs) == spec.n, value=f"{len(qs)} of {spec.n}")]
    for s, (lo, hi) in spec.blueprint.items():
        rows.append(
            ps.CheckRow(
                rule=f"{s} questions",
                ok=lo <= counts[s] <= hi,
                value=f"{counts[s]} (needs {lo}{'' if lo == hi else f'-{hi}'})",
            )
        )
    rows += [
        ps.CheckRow(
            rule="Difficulty band",
            ok=spec.difficulty[0] <= avg <= spec.difficulty[1],
            value=f"average {avg:.2f} (band {spec.difficulty[0]}-{spec.difficulty[1]})",
        ),
        ps.CheckRow(
            rule="One question per family",
            ok=max(fams.values(), default=0) <= 1,
            value=f"{len(fams)} families",
        ),
        ps.CheckRow(
            rule="No quarantined questions", ok=not quar, value=f"{len(quar)} quarantined on paper"
        ),
        ps.CheckRow(
            rule="Exposure cap",
            ok=worst_pct is not None and worst_pct <= (spec.cap_pct or 100),
            value=f"worst insider {worst_pct:g}% (cap {spec.cap_pct:g}%)"
            if worst_pct is not None
            else "no paper",
        ),
    ]
    return ps.BlueprintCheck(ok=all(r.ok for r in rows), details=rows)


def advise(
    db: Session, old: models.Paper, removed: int, rebuilt: bool, inputs: ps.AdvisorInputs
) -> ps.Advisor:
    """Rule-based scope advisor: five tests drawn from the Supreme Court's 2024 reasoning."""
    exam = db.get(models.Exam, old.exam_id)
    before_exam = exam is not None and clock.to_utc(clock.now()) < clock.to_utc(exam.starts_at)
    share = removed / max(len(old.question_ids), 1)
    quarantined = set(db.scalars(select(models.Quarantine.question_id)))
    upstream = any(qs & quarantined for qs in exposure_sets(db).values())
    scores = ps.AdvisorScores(
        exposed_share=round(share, 2),
        spread=SPREAD_SCORE[inputs.spread],
        source_position=1.0 if upstream else 0.3,
        beneficiaries=0.2 if inputs.beneficiaries_identifiable else 0.9,
        calendar_cost=round(max(0.0, min(1.0, 1 - inputs.days_to_admission / 60)), 2),
    )
    tests = [
        f"Exposed share: {removed} of {len(old.question_ids)} questions ({share:.0%}).",
        f"Spread: {inputs.spread.replace('_', ' ')}.",
        "Source: upstream (setting or translation), which reaches every form."
        if upstream
        else "Source: at a centre, which reaches one centre.",
        "Beneficiaries can be identified."
        if inputs.beneficiaries_identifiable
        else "Beneficiaries cannot be identified.",
        f"{inputs.days_to_admission} days until admissions.",
    ]
    if not rebuilt:
        rec, why = (
            "postpone",
            "No paper meets the blueprint, difficulty band and exposure cap "
            "without the quarantined items.",
        )
    elif before_exam:
        rec, why = (
            "replace",
            (
                f"The exam has not started. {removed} leaked "
                f"item{'s' if removed != 1 else ''} can be swapped for unexposed ones of the "
                "same subject and difficulty; nobody sits the leaked questions."
            ),
        )
    elif inputs.spread == "national" and share > 0.25 and not inputs.beneficiaries_identifiable:
        rec, why = (
            "full_cancellation",
            "A large share leaked nationally and beneficiaries cannot be separated "
            "from honest candidates.",
        )
    elif inputs.spread == "one_centre" or (
        inputs.beneficiaries_identifiable and inputs.spread == "several_centres" and share > 0.1
    ):
        rec, why = (
            "retest_centre",
            "The leak is contained to identifiable centres; re-test those candidates only.",
        )
    else:
        rec, why = "score_out", "Few items leaked; score them out for everyone and keep the exam."
    return ps.Advisor(
        recommendation=rec,
        recommendation_label=ps.RECOMMENDATION_LABELS[rec],
        scores=scores,  # type: ignore[arg-type]
        explanation=why,
        tests=tests,
    )


def rebuild(
    db: Session, actor: models.User, paper_id: uuid.UUID, inputs: ps.AdvisorInputs | None
) -> ps.RebuildOut:
    old = db.get(models.Paper, paper_id)
    if old is None:
        raise LookupError("no such paper")
    inputs = inputs or ps.AdvisorInputs()
    spec = _spec_like(db, old)
    affected = [q for q in old.question_ids if q in spec.exclude]
    keep = {q for q in old.question_ids if q not in spec.exclude}
    its = compiler.items(db)
    exposure = compiler._exposure_str(db)
    # first try: keep every unaffected question (smallest diff); then a full recompile
    result = model.solve(its, exposure, model.Spec(**{**spec.__dict__, "pin": keep}))
    if result is None:
        result = model.solve(its, exposure, spec)
    exam = db.get(models.Exam, old.exam_id)
    assert exam is not None
    new = None
    if result is not None:
        pool = [it for it in its if it.id not in spec.exclude]
        base = {
            "baseline_random": model.random_baseline(pool, exposure, spec)["worst_exposure_pct"],
            "baseline_normal": model.normal_baseline(pool, exposure, spec)["worst_exposure_pct"],
        }
        new = compiler.new_paper(
            db,
            actor,
            exam,
            result,
            old,
            {
                "removed": len(set(old.question_ids) - set(result.chosen)),
                "quarantined_on_old": len(affected),
                **base,
            },
            event="phoenix.rebuild",
        )
    else:
        ledger.append(
            db,
            actor.id,
            "phoenix.rebuild",
            "paper",
            str(old.id),
            {"result": "no_fair_paper", "quarantined_on_old": len(affected)},
        )
    chosen = result.chosen if result else []
    removed = sorted(set(old.question_ids) - set(chosen)) if result else sorted(affected)
    added = sorted(set(chosen) - set(old.question_ids))
    check = blueprint_check(db, chosen, spec, new.worst_exposure_pct if new else None)
    return ps.RebuildOut(
        new_paper=compiler.paper_schema(db, new) if new else None,
        old_paper=compiler.paper_schema(db, old),
        diff=ps.Diff(removed=removed, added=added, kept=len(set(old.question_ids) & set(chosen))),
        blueprint_check=check,
        advisor=advise(db, old, len(affected), result is not None, inputs),
    )
