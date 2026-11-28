"""Risk Compiler CP-SAT model (guide 8.1). Owner: P2.

    x_i in {0,1}                      question i is on the paper
    sum x_i = N                       paper length
    min_s <= sum_{i in s} x_i <= max_s   blueprint per subject
    L*N <= sum d_i x_i <= U*N         difficulty band (average difficulty in [L, U])
    sum_{i in f} x_i <= 1             one question per family
    sum_{i in t} x_i <= topic_max     syllabus spread per topic
    sum_{i new} x_i >= min_new        enough questions written this cycle (old items
                                      may already circulate in guide books)
    x_i = 0                           decoys, quarantined, excluded
    x_i = 1                           questions pinned (Phoenix keeps unaffected items)
    sum_i w_i E[a][i] x_i <= T        for every insider a
    T * 100 <= cap * total_marks      the exposure cap

Phase 1 minimises T; phase 2 fixes T and minimises total exposure (sum over
insiders), so ties are broken towards papers fewer people know anything about.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Item:
    id: str
    subject: str
    topic: str
    family: str
    difficulty: int
    marks: int
    fresh: float = 0.0  # creation time; the "normal" baseline takes the newest first
    new: bool = False  # written this cycle


@dataclass
class Spec:
    n: int
    blueprint: dict[str, tuple[int, int]]
    difficulty: tuple[float, float]
    cap_pct: float | None = 20.0
    topic_max: int = 3
    min_new: int = 0
    exclude: set[str] = field(default_factory=set)
    pin: set[str] = field(default_factory=set)
    time_limit_s: float = 10.0
    seed: int = 42


@dataclass
class Result:
    chosen: list[str]
    worst_marks: int
    total_marks: int
    solve_ms: int
    status: str

    @property
    def worst_pct(self) -> float:
        return round(100 * self.worst_marks / max(self.total_marks, 1), 1)


def _scaled(x: float) -> int:
    return round(x * 100)


def solve(items: list[Item], exposure: dict[str, set[str]], spec: Spec) -> Result | None:
    """Return the minimax paper, or None if no paper meets every rule (including the cap)."""
    from ortools.sat.python import cp_model

    t0 = time.perf_counter()
    eligible = [it for it in items if it.id not in spec.exclude]
    if spec.pin - {it.id for it in eligible}:
        return None
    m = cp_model.CpModel()
    x = {it.id: m.new_bool_var(f"x_{k}") for k, it in enumerate(eligible)}
    m.add(sum(x.values()) == spec.n)
    for subj, (lo, hi) in spec.blueprint.items():
        s = [x[it.id] for it in eligible if it.subject == subj]
        m.add(sum(s) >= lo)
        m.add(sum(s) <= hi)
    allowed = set(spec.blueprint)
    for it in eligible:
        if allowed and it.subject not in allowed:
            m.add(x[it.id] == 0)
        if it.id in spec.pin:
            m.add(x[it.id] == 1)
    if spec.min_new:
        m.add(sum(x[it.id] for it in eligible if it.new) >= spec.min_new)
    diff = sum(_scaled(it.difficulty) * x[it.id] for it in eligible)
    m.add(diff >= _scaled(spec.difficulty[0]) * spec.n)
    m.add(diff <= _scaled(spec.difficulty[1]) * spec.n)
    by: dict[tuple[str, str], list[Any]] = {}
    for it in eligible:
        by.setdefault(("f", it.family), []).append(x[it.id])
        by.setdefault(("t", it.subject + "/" + it.topic), []).append(x[it.id])
    for (kind, _), vs in by.items():
        m.add(sum(vs) <= (1 if kind == "f" else spec.topic_max))

    total_marks = sum(it.marks * x[it.id] for it in eligible)
    max_total = sum(sorted((it.marks for it in eligible), reverse=True)[: spec.n])
    t = m.new_int_var(0, max_total, "T")
    loads = []
    marks = {it.id: it.marks for it in eligible}
    for qs in exposure.values():
        terms = [marks[q] * x[q] for q in qs if q in x]
        if terms:
            load = sum(terms)
            m.add(load <= t)
            loads.append(load)
    if spec.cap_pct is not None:
        m.add(t * 10000 <= round(spec.cap_pct * 100) * total_marks)
    m.minimize(t)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = spec.time_limit_s
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = spec.seed
    status = solver.solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    best_t = int(solver.value(t))
    # phase 2: same worst case, least total exposure; then deterministic tie-break by id order
    m.add(t <= best_t)
    order = sorted(eligible, key=lambda it: it.id)
    tie = sum((k % 7) * x[it.id] for k, it in enumerate(order))
    m.minimize(sum(loads) * 1000 + tie if loads else tie)
    solver.parameters.max_time_in_seconds = max(1.0, spec.time_limit_s / 2)
    status2 = solver.solve(m)
    if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        status = status2
    chosen = sorted(it.id for it in eligible if solver.value(x[it.id]))
    tm = sum(marks[i] for i in chosen)
    worst = max(
        (sum(marks[q] for q in qs if q in set(chosen)) for qs in exposure.values()), default=0
    )
    return Result(
        chosen=chosen,
        worst_marks=worst,
        total_marks=tm,
        solve_ms=round((time.perf_counter() - t0) * 1000),
        status="optimal" if status == cp_model.OPTIMAL else "feasible",
    )


# --------------------------------------------------------------------------- baselines


def worst_of(chosen: list[str], items: dict[str, Item], exposure: dict[str, set[str]]) -> float:
    total = sum(items[i].marks for i in chosen) or 1
    s = set(chosen)
    worst = max((sum(items[q].marks for q in qs & s) for qs in exposure.values()), default=0)
    return round(100 * worst / total, 1)


def _fits_band(chosen: list[Item], spec: Spec) -> bool:
    avg = sum(it.difficulty for it in chosen) / max(len(chosen), 1)
    return spec.difficulty[0] <= avg <= spec.difficulty[1]


def _greedy(pool: list[Item], spec: Spec) -> list[Item] | None:
    """Fill the blueprint minimums from `pool` order, one per family; new items first
    until `min_new` is met."""
    chosen: list[Item] = []
    fams: set[str] = set()
    topics: dict[str, int] = {}
    count: dict[str, int] = dict.fromkeys(spec.blueprint, 0)

    def take(cands: list[Item], limit: int) -> None:
        for it in cands:
            if len(chosen) >= limit:
                return
            if it.id in spec.exclude or it.subject not in count or it.family in fams:
                continue
            tk = it.subject + "/" + it.topic
            full = count[it.subject] >= spec.blueprint[it.subject][0]
            if full or topics.get(tk, 0) >= spec.topic_max:
                continue
            chosen.append(it)
            fams.add(it.family)
            topics[tk] = topics.get(tk, 0) + 1
            count[it.subject] += 1

    take([it for it in pool if it.new], spec.min_new)
    take(pool, spec.n)
    return chosen if len(chosen) == spec.n else None


def random_baseline(
    items: list[Item], exposure: dict[str, set[str]], spec: Spec, draws: int = 200
) -> dict[str, float]:
    """Random papers that meet the blueprint and band. Reports the mean worst exposure."""
    rng = random.Random(spec.seed)
    by_id = {it.id: it for it in items}
    vals: list[float] = []
    tries = 0
    while len(vals) < draws and tries < draws * 20:
        tries += 1
        pool = items[:]
        rng.shuffle(pool)
        paper = _greedy(pool, spec)
        if paper and _fits_band(paper, spec):
            vals.append(worst_of([it.id for it in paper], by_id, exposure))
    if not vals:
        return {"worst_exposure_pct": 0.0, "p90_worst_exposure_pct": 0.0, "draws": 0}
    vals.sort()
    return {
        "worst_exposure_pct": round(sum(vals) / len(vals), 1),
        "p90_worst_exposure_pct": vals[int(0.9 * (len(vals) - 1))],
        "draws": len(vals),
    }


def normal_baseline(
    items: list[Item], exposure: dict[str, set[str]], spec: Spec
) -> dict[str, float]:
    """The usual way: freshest questions first (this cycle's), syllabus and difficulty only."""
    by_id = {it.id: it for it in items}
    pool = sorted(items, key=lambda it: (-it.fresh, it.id))
    paper = _greedy(pool, spec)
    if paper is None:
        return {"worst_exposure_pct": 0.0}
    # nudge into the difficulty band by swapping in the next-freshest items of the same subject
    if not _fits_band(paper, spec):
        rest = [it for it in pool if it not in paper]
        for k, cur in enumerate(list(paper)):
            for cand in rest:
                if cand.subject != cur.subject or cand.family in {p.family for p in paper}:
                    continue
                trial = paper[:k] + [cand] + paper[k + 1 :]
                if abs(
                    sum(i.difficulty for i in trial) / len(trial) - sum(spec.difficulty) / 2
                ) < abs(sum(i.difficulty for i in paper) / len(paper) - sum(spec.difficulty) / 2):
                    paper = trial
                    rest.remove(cand)
                    break
            if _fits_band(paper, spec):
                break
    return {"worst_exposure_pct": worst_of([it.id for it in paper], by_id, exposure)}
