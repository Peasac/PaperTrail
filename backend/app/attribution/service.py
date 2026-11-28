"""Attribution Engine (module 6). Owner: P3. Contract from PLAN section 5.

Never accuses: ranked leads with likelihood ratios, or "inconclusive", always
returned with the notice (CLAUDE.md rule 2).
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import ledger
from app.attribution import lr
from app.attribution.schemas import (
    STATUS_LABELS,
    Attribution,
    BookletChain,
    Contributions,
    RankedLead,
)
from app.core import clock
from app.core.config import settings
from app.db import models

TAU_KEY = "attribution_tau"
DEFAULT_TAU = 3.0


def tau(db: Session) -> float:
    row = db.get(models.AppState, TAU_KEY)
    if row and "tau_log10" in row.value:
        return float(row.value["tau_log10"])
    if settings.ATTRIBUTION_TAU_LOG10 is not None:
        return float(settings.ATTRIBUTION_TAU_LOG10)
    return DEFAULT_TAU


def set_tau(db: Session, value: float, meta: dict[str, Any]) -> None:
    row = db.get(models.AppState, TAU_KEY)
    v = {"tau_log10": value, **meta}
    if row is None:
        db.add(models.AppState(key=TAU_KEY, value=v))
    else:
        row.value = v


def context(db: Session) -> dict[str, Any]:
    """Everything the LR needs that does not depend on the leak (cached by callers)."""
    from app.dna.codebook import codebook, positions
    from app.exposure.service import behaviour_scores, exposure_sets

    decoys = {
        str(q.id): u.code
        for q, u in db.execute(
            select(models.Question, models.User).join(
                models.User, models.User.id == models.Question.decoy_owner_user_id
            )
        )
    }
    return {
        "exposure": {c: {str(q) for q in qs} for c, qs in exposure_sets(db).items()},
        "book": {u: {str(q): v for q, v in e.items()} for u, e in codebook(db).items()},
        "decoy_owner": decoys,
        "behaviour": behaviour_scores(db),
        "k": {str(q): k for q, k in positions(db).items()},  # signed-off versions only
    }


def observations(db: Session, leak_id: uuid.UUID) -> list[lr.Obs]:
    from app.dna.codebook import positions

    ks = {str(q): k for q, k in positions(db).items()}  # signed-off versions only
    rows = db.scalars(select(models.LeakMatch).where(models.LeakMatch.leak_item_id == leak_id))
    return [
        lr.Obs(
            question_id=str(r.question_id),
            variant_index=r.variant_index,
            option_perm=r.option_perm,
            guessability=r.guessability,
            k=max(1, ks.get(str(r.question_id), 0)),
            is_decoy=r.is_decoy_hit,
        )
        for r in rows
    ]


def attribute(db: Session, leak_id: uuid.UUID) -> Attribution:
    """Rank insiders by likelihood ratio (guide 8.3). Status `lead` only when the top
    log10_lr >= tau and coverage >= 0.8; otherwise `inconclusive` with the top 3."""
    from app.radar.match import matcher_for

    leak = db.get(models.LeakItem, leak_id)
    if leak is None:
        raise LookupError(f"no leak {leak_id}")
    ctx = context(db)
    th = matcher_for(db).th
    obs = observations(db, leak_id)
    scores = lr.score_all(
        obs,
        ctx["exposure"],
        ctx["book"],
        ctx["decoy_owner"],
        ctx["behaviour"],
        settings.ATTRIBUTION_EPSILON,
        th["guess_max"],
    )
    t = tau(db)
    status = lr.decide(scores, t) if obs else "inconclusive"
    shown = scores if status == "lead" else scores[:3]
    users = {u.code: u for u in db.scalars(select(models.User))}
    db.execute(delete(models.AttributionRow).where(models.AttributionRow.leak_item_id == leak_id))
    for i, s in enumerate(scores, start=1):
        db.add(
            models.AttributionRow(
                leak_item_id=leak_id,
                user_id=users[s.user_code].id,
                log10_lr=s.log10_lr,
                coverage=s.coverage,
                prior_mult=s.prior_mult,
                coalition_flag=s.coalition,
                rank=i,
                status=status if i == 1 else "inconclusive",
                contributions=_contrib(s).model_dump(),
                created_at=clock.now(),
            )
        )
    db.flush()
    ledger.append(
        db,
        None,
        "attribution.rank",
        "leak_item",
        str(leak_id),
        {
            "status": status,
            "tau_log10": t,
            "top": [
                {
                    "user_id": str(users[s.user_code].id),
                    "log10_lr": s.log10_lr,
                    "coverage": s.coverage,
                }
                for s in shown[:3]
            ],
        },
    )
    return _schema(db, leak, status, t, shown)


def _contrib(s: lr.Score) -> Contributions:
    return Contributions(
        variants_log10=round(s.variants, 3),
        option_order_log10=round(s.options, 3),
        decoy_log10=round(s.decoy, 3),
        prior_log10=round(s.prior, 3),
    )


def _schema(
    db: Session, leak: models.LeakItem, status: str, t: float, shown: list[lr.Score]
) -> Attribution:
    return Attribution(
        leak_id=str(leak.id),
        status=status,
        status_label=STATUS_LABELS[status],
        tau_log10=t,  # type: ignore[arg-type]
        ranked=[
            RankedLead(
                rank=i,
                user_code=s.user_code,
                log10_lr=s.log10_lr,
                coverage=s.coverage,
                prior_mult=s.prior_mult,
                coalition_flag=s.coalition,
                contributions=_contrib(s),
            )
            for i, s in enumerate(shown, start=1)
        ],
        booklet_chain=booklet_chain(db, leak.booklet_id) if leak.booklet_id else None,
    )


def booklet_chain(db: Session, booklet_id: int) -> BookletChain | None:
    from app.dna.booklets import lookup_booklet
    from app.seals.service import handlers_for_packet, packet_status

    b = lookup_booklet(db, booklet_id)
    if b is None:
        return None
    return BookletChain(
        booklet=b,
        envelope=packet_status(db, b.envelope_id),
        handlers=handlers_for_packet(db, b.envelope_id),
    )


def stored(db: Session, leak_id: uuid.UUID) -> Attribution | None:
    """The last ranking for this leak, without recomputing."""
    leak = db.get(models.LeakItem, leak_id)
    rows = list(
        db.scalars(
            select(models.AttributionRow)
            .where(models.AttributionRow.leak_item_id == leak_id)
            .order_by(models.AttributionRow.rank)
        )
    )
    if leak is None or not rows:
        return None
    codes = {u.id: u.code for u in db.scalars(select(models.User))}
    status = rows[0].status
    shown = rows if status == "lead" else rows[:3]
    return Attribution(
        leak_id=str(leak_id),
        status=status,
        status_label=STATUS_LABELS[status],
        tau_log10=tau(db),  # type: ignore[arg-type]
        ranked=[
            RankedLead(
                rank=r.rank,
                user_code=codes[r.user_id],
                log10_lr=r.log10_lr,
                coverage=r.coverage,
                prior_mult=r.prior_mult,
                coalition_flag=r.coalition_flag,
                contributions=Contributions(**r.contributions),
            )
            for r in shown
        ],
        booklet_chain=booklet_chain(db, leak.booklet_id) if leak.booklet_id else None,
    )
