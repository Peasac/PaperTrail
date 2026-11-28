"""Likelihood ratio per insider (guide 8.3). Owner: P3. Pure functions, no database.

For each matched position q where the version can be read (k_q versions):
    leak shows the insider's version   -> + log10((1 - eps) * k_q)
    leak shows another version         -> + log10(eps * k_q / (k_q - 1))
Option order is one more position with k = 24 (4! orders).
Each position is weighted by (1 - guessability). A decoy only one insider saw adds
a capped bonus. The behaviour prior is clipped to [0.5, 2] and only nudges.
Coverage is the share of specific matched items the insider could have seen.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

OPTION_K = 24
DECOY_PER_HIT = 2.5
DECOY_CAP = 4.0
LEAD_COVERAGE = 0.8


@dataclass
class Obs:
    question_id: str
    variant_index: int | None
    option_perm: list[int] | None
    guessability: float
    k: int
    is_decoy: bool


@dataclass
class Score:
    user_code: str
    log10_lr: float
    coverage: float
    prior_mult: float
    variants: float = 0.0
    options: float = 0.0
    decoy: float = 0.0
    prior: float = 0.0
    coalition: bool = False
    covered: set[str] = field(default_factory=set)


def _term(agree: bool, k: int, eps: float) -> float:
    return math.log10((1 - eps) * k) if agree else math.log10(eps * k / (k - 1))


def score_all(
    obs: list[Obs],
    exposure: dict[str, set[str]],
    book: dict[str, dict[str, tuple[int, list[int]]]],
    decoy_owner: dict[str, str],
    behaviour: dict[str, float],
    eps: float,
    guess_max: float,
) -> list[Score]:
    specific = [o for o in obs if o.is_decoy or o.guessability <= guess_max]
    out: list[Score] = []
    for user, seen in exposure.items():
        s = Score(user_code=user, log10_lr=0.0, coverage=0.0, prior_mult=1.0)
        hits = 0
        mine = book.get(user, {})
        for o in specific:
            if o.is_decoy:
                if decoy_owner.get(o.question_id) == user:
                    hits += 1
                    s.covered.add(o.question_id)
                continue
            if o.question_id not in seen:
                continue
            s.covered.add(o.question_id)
            w = max(0.0, 1.0 - o.guessability)
            entry = mine.get(o.question_id)
            if entry is None:
                continue
            if o.variant_index is not None and o.k > 1:
                s.variants += w * _term(entry[0] == o.variant_index, o.k, eps)
            if o.option_perm is not None and entry[1]:
                s.options += w * _term(list(entry[1]) == list(o.option_perm), OPTION_K, eps)
        s.decoy = min(DECOY_CAP, DECOY_PER_HIT * hits)
        s.coverage = round(len(s.covered) / len(specific), 3) if specific else 0.0
        s.prior_mult = round(min(2.0, max(0.5, 0.5 + 1.5 * behaviour.get(user, 0.0))), 3)
        s.prior = math.log10(s.prior_mult)
        s.log10_lr = round(s.variants + s.options + s.decoy + s.prior, 3)
        out.append(s)
    out.sort(key=lambda s: (-s.log10_lr, -s.coverage, s.user_code))
    # coalition: the top insider cannot explain the leak alone, but two together can
    if out and specific and out[0].coverage < LEAD_COVERAGE:
        top = out[0]
        for other in out[1:4]:
            if len(top.covered | other.covered) / len(specific) >= LEAD_COVERAGE:
                top.coalition = other.coalition = True
                break
    return out


def decide(scores: list[Score], tau: float) -> str:
    if scores and scores[0].log10_lr >= tau and scores[0].coverage >= LEAD_COVERAGE:
        return "lead"
    return "inconclusive"
