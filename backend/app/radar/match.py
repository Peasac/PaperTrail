"""Match leaked questions against every real question, variant and decoy. Owner: P3.

Engine (guide 8.5). The guide's sentence-transformer model is used when it is
installed and its weights are in MODELS_DIR (`pip install -e ".[forensics]"`);
otherwise a local character n-gram TF-IDF model does the same job offline. Numbers
are masked before comparing, so a leak written with different numbers still lands
on the right question; the numbers then decide which version it was.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.core.config import REPO_ROOT
from app.dna.schemas import MatchTarget
from app.radar.split import LeakQuestion
from app.radar.text import close, normalise, numbers

# thresholds per engine (cosine similarity); the TF-IDF ones were set on our bank
THRESHOLDS = {
    "tfidf": {"match": 0.50, "strong": 0.62, "guess_max": 0.62},
    "embedding": {"match": 0.80, "strong": 0.85, "guess_max": 0.70},
}
MASK = re.compile(r"\d+(?:\.\d+)?")


def mask(text: str) -> str:
    return MASK.sub(" # ", normalise(text))


@dataclass
class Match:
    leak_q_index: int
    leak_text: str
    question_id: str
    family_id: str
    variant_index: int | None
    option_perm: list[int] | None
    similarity: float
    guessability: float
    is_decoy_hit: bool
    k: int  # number of versions of the matched question
    lang: str = "en"  # which language version it matched


class Matcher:
    """Built once per bank; holds the corpus vectors in memory."""

    def __init__(self, targets: list[MatchTarget], public: list[str]) -> None:
        self.targets = targets
        self.public = public
        self.engine = "tfidf"
        texts = [mask(t.text + " " + " ".join(t.options)) for t in targets]
        ptexts = [mask(p) for p in public]
        model = _embedding_model()
        if model is not None:
            self.engine = "embedding"
            self._encode = lambda xs: np.asarray(model.encode(xs, normalize_embeddings=True))
        else:
            from sklearn.feature_extraction.text import TfidfVectorizer

            vec = TfidfVectorizer(
                analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1
            )
            vec.fit(texts + ptexts)

            def enc(xs: list[str]) -> Any:
                m = vec.transform(xs)
                return m

            self._encode = enc
        self.tv = self._encode(texts)
        self.pv = self._encode(ptexts)
        self.th = THRESHOLDS[self.engine]
        self.by_q: dict[tuple[str, str], list[int]] = {}
        for i, t in enumerate(targets):
            self.by_q.setdefault((t.question_id, t.lang), []).append(i)
        # guessability is a property of the question, not of the language it leaks in:
        # a Hindi leak is scored with its English version (the public corpus is English)
        en_guess = (
            self._sims(self.tv, self.pv).max(axis=1) if self.public else np.zeros(len(targets))
        )
        self.guess_en: dict[tuple[str, int | None], float] = {}
        for i, t in enumerate(targets):
            if t.lang == "en":
                self.guess_en[(t.question_id, t.variant_index)] = float(en_guess[i])

    def _sims(self, a: Any, b: Any) -> np.ndarray:
        s = a @ b.T
        return np.asarray(s.todense() if hasattr(s, "todense") else s)

    def match(self, qs: list[LeakQuestion]) -> list[Match]:
        from rapidfuzz import fuzz

        if not qs:
            return []
        lv = self._encode([mask(q.full) for q in qs])
        sims = self._sims(lv, self.tv)
        guess = self._sims(lv, self.pv).max(axis=1) if self.public else np.zeros(len(qs))
        out: list[Match] = []
        used: set[str] = set()
        for row, q in enumerate(qs):
            order = np.argsort(-sims[row])
            free = [int(i) for i in order[:40] if self.targets[int(i)].question_id not in used]
            if not free:
                continue
            # near-ties (same wording, numbers masked) are settled by the numbers;
            # on a full tie a real question beats a decoy
            top = float(sims[row, free[0]])
            lnums = numbers(q.full)
            near = [i for i in free if float(sims[row, i]) >= top - 0.03]
            best = max(
                near,
                key=lambda i: (
                    sum(1 for n in self.targets[i].numbers if any(close(n, x) for x in lnums)),
                    not self.targets[i].is_decoy,
                    float(sims[row, i]),
                ),
            )
            sim = float(sims[row, best])
            if sim < self.th["match"]:
                continue
            t = self.targets[best]
            qnums = numbers(q.full)
            variants = [self.targets[i] for i in self.by_q[(t.question_id, t.lang)]]
            # confirm with fuzzy text or shared numbers
            ratio = fuzz.token_set_ratio(mask(q.text), mask(t.text))
            vi, overlap = _pick_variant(variants, qnums)
            if ratio < 70 and overlap < 2:
                continue
            g = float(guess[row])
            if t.lang != "en":
                g = max(g, self.guess_en.get((t.question_id, t.variant_index), 0.0))
            if t.is_decoy and (sim < self.th["strong"] or g > self.th["guess_max"] or overlap < 1):
                # a decoy hit must be specific: close wording, its own numbers, not generic
                continue
            chosen = next((v for v in variants if v.variant_index == vi), variants[0])
            used.add(t.question_id)
            out.append(
                Match(
                    leak_q_index=q.index,
                    leak_text=q.full[:600],
                    question_id=t.question_id,
                    family_id=t.family_id,
                    variant_index=vi,
                    option_perm=_perm(q.options, chosen.options),
                    similarity=round(sim, 3),
                    guessability=round(g, 3),
                    is_decoy_hit=t.is_decoy,
                    k=len(variants) if variants[0].variant_index is not None else 1,
                    lang=t.lang,
                )
            )
        return out


def _pick_variant(variants: list[MatchTarget], leak_nums: list[float]) -> tuple[int | None, int]:
    """Which version the leak shows: the one whose numbers it shares most."""
    if variants[0].variant_index is None:
        hits = sum(1 for n in variants[0].numbers if any(close(n, m) for m in leak_nums))
        return None, hits
    scored = []
    for v in variants:
        hits = sum(1 for n in v.numbers if any(close(n, m) for m in leak_nums))
        scored.append((hits, v.variant_index))
    scored.sort(reverse=True)
    best_hits, best_vi = scored[0]
    runner = scored[1][0] if len(scored) > 1 else -1
    if best_hits == 0 or best_hits == runner:
        return None, best_hits  # no numbers, or they do not tell the versions apart
    return best_vi, best_hits


def _perm(leak_opts: list[str], opts: list[str]) -> list[int] | None:
    """Option order the leak shows, as indices into the version's options."""
    from rapidfuzz import fuzz

    if len(leak_opts) < len(opts) or len(opts) < 3:
        return None
    perm: list[int] = []
    for lo in leak_opts[: len(opts)]:
        scores = [fuzz.ratio(normalise(lo), normalise(o)) for o in opts]
        j = int(np.argmax(scores))
        if scores[j] < 75 or j in perm:
            return None
        perm.append(j)
    return perm


def _embedding_model() -> Any:
    """The guide's multilingual model, only if installed and present locally (no downloads)."""
    from app.radar import engines

    if engines.matching()["engine"] != "embedding":
        return None
    path = engines.model_dir()
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    return SentenceTransformer(str(path), device="cpu")


def public_corpus() -> list[str]:
    import json

    p = REPO_ROOT / "data" / "public_corpus" / "corpus.json"
    return [row["text"] for row in json.loads(p.read_text(encoding="utf-8"))] if p.exists() else []


_lock = threading.Lock()
_cache: dict[str, Matcher] = {}


def matcher_for(db: Any) -> Matcher:
    """Cached per bank version (question and variant counts)."""
    from sqlalchemy import func, select

    from app.db import models
    from app.dna.bank import match_corpus

    nq = db.scalar(select(func.count(models.Question.id)))
    nv = db.scalar(select(func.count(models.Variant.id)))
    nt = db.scalar(select(func.count(models.Translation.id)))
    first = db.scalar(select(models.Question.id).order_by(models.Question.code).limit(1))
    key = f"{nq}:{nv}:{nt}:{first}"  # a re-seeded bank gets new ids
    with _lock:
        if key not in _cache:
            _cache.clear()
            _cache[key] = Matcher(match_corpus(db), public_corpus())
        return _cache[key]
