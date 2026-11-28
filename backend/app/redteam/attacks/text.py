"""Text attacks: retype, handwrite from memory, paraphrase, mix, answer key, dilute."""

from __future__ import annotations

import random
import re

from app.radar.split import LeakQuestion, split_questions
from app.redteam.artifact import Artifact, handwriting, join

SYNONYMS = [
    (r"\bWhat is\b", "Find"),
    (r"\bHow much\b", "Calculate how much"),
    (r"\bHow far\b", "Find how far"),
    (r"\bHow fast\b", "Find how fast"),
    (r"\bHow long\b", "Find how long"),
    (r"\bcalculate\b", "find"),
    (r"\bWhich\b", "Name the"),
    (r"\bmoves\b", "travels"),
    (r"\bcovers\b", "travels"),
    (r"\bstarts from rest\b", "begins at rest"),
    (r"\bsteady\b", "constant"),
    (r"\buniformly\b", "evenly"),
    (r"\bmainly responsible for\b", "chiefly in charge of"),
    (r"\bcommonly known as\b", "usually called"),
    (r"\bpasses\b", "flows past"),
    (r"\brests\b", "sits"),
    (r"\bproduced\b", "given off"),
]
FILLER = {"the", "a", "an", "of", "its", "in", "is", "it", "to"}


def retype(a: Artifact, rng: random.Random) -> Artifact:
    """Text only: every image mark and all formatting are lost."""
    return Artifact(
        "text", join(a.questions()), source_users=a.source_users, note="retyped: text only"
    )


def _memory(q: LeakQuestion, rng: random.Random, drop: float = 0.2) -> LeakQuestion:
    words = q.text.split()
    out = []
    for w in words:
        if re.search(r"\d", w):
            out.append(w)  # numbers are remembered
        elif (
            w.lower().strip(",.?") in FILLER and rng.random() < drop * 2 or rng.random() < drop / 2
        ):
            continue
        else:
            out.append(w)
    keep_opts = rng.random() < 0.6
    return LeakQuestion(q.index, " ".join(out), q.options[:] if keep_opts else [])


def handwrite(a: Artifact, rng: random.Random) -> Artifact:
    """From memory: about 12 questions, numbers kept, ~20% of words dropped or changed,
    some options forgotten, order shuffled, then written by hand and photographed."""
    qs = [q for q in a.questions()]
    rng.shuffle(qs)
    picked = [_memory(q, rng) for q in qs[: min(12, len(qs))]]
    text = join(picked)
    return Artifact(
        "image",
        text,
        image=handwriting(text, rng),
        source_users=a.source_users,
        note=f"handwritten from memory: {len(picked)} questions",
    )


def hindi(a: Artifact, rng: random.Random) -> Artifact:
    """A translator passes on their Hindi version: about 12 questions, retyped, shuffled."""
    qs = split_questions(a.text_hi) if a.text_hi else a.questions()
    rng.shuffle(qs)
    picked = qs[: min(12, len(qs))]
    return Artifact(
        "text",
        join(picked),
        source_users=a.source_users,
        note=f"Hindi version retyped: {len(picked)} questions",
    )


def paraphrase(a: Artifact, rng: random.Random) -> Artifact:
    qs = []
    for q in a.questions():
        t = q.text
        for pat, rep in SYNONYMS:
            if rng.random() < 0.8:
                t = re.sub(pat, rep, t, flags=re.I)
        qs.append(LeakQuestion(q.index, t, q.options))
    rng.shuffle(qs)
    return Artifact(
        "text", join(qs), source_users=a.source_users, note="paraphrased with a rule set"
    )


def mix(a: Artifact, b: Artifact, rng: random.Random) -> Artifact:
    """Two insiders take questions alternately from their copies."""
    qa, qb = a.questions(), b.questions()
    rng.shuffle(qa)
    rng.shuffle(qb)
    out = []
    for i in range(12):
        src = qa if i % 2 == 0 else qb
        if src:
            out.append(src.pop())
    return Artifact(
        "text", join(out), source_users=a.source_users + b.source_users, note="two copies mixed"
    )


def answer_key(a: Artifact, rng: random.Random) -> Artifact:
    qs = a.questions()
    letters = "ABCD"
    text = "\n".join(f"{i}. {rng.choice(letters)}" for i in range(1, len(qs) + 1))
    return Artifact(
        "text", "Answer key\n" + text, source_users=a.source_users, note="answer key only"
    )


def dilute(a: Artifact, rng: random.Random, generic: list[str]) -> Artifact:
    """Hide 12 leaked questions among 300 generic ones."""
    qs = a.questions()
    rng.shuffle(qs)
    leaked = qs[:12]
    pool = []
    for i in range(300 - len(leaked)):
        t = generic[i % len(generic)]
        t = re.sub(r"\d+", lambda m: str(int(m.group()) + rng.randint(1, 9)), t)
        pool.append(LeakQuestion(0, t))
    allq = pool + leaked
    rng.shuffle(allq)
    return Artifact(
        "text",
        join(allq),
        source_users=a.source_users,
        note=f"diluted: {len(leaked)} among {len(allq)}",
    )
