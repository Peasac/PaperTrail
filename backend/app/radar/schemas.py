"""LeakRadar models (PLAN section 4.7). Owner: P3."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.core.schemas import Booklet, UtcDatetime

VerdictLabel = Literal["real", "not_our_paper", "inconclusive"]
VERDICT_TEXT: dict[str, str] = {
    "real": "Real: matches our paper",
    "not_our_paper": "Not our paper",
    "inconclusive": "Inconclusive",
}


class VerdictBrief(BaseModel):
    label: VerdictLabel
    label_text: str


class Verdict(VerdictBrief):
    reason: str


class LeakSummary(BaseModel):
    leak_id: str
    source: str
    source_ref: str | None = None
    first_seen_at: UtcDatetime
    status: Literal["processing", "done", "failed"]
    verdict: VerdictBrief | None = None
    matched_count: int = 0
    posted_at: UtcDatetime | None = None  # when the source posted it (LeakWatch items)
    post_text: str | None = None


class Decoded(BaseModel):
    qr_valid: bool | None = None
    booklet_id: int | None = None
    booklet_source: str | None = None  # "qr" or "typography": which layer named the booklet
    typography_booklet_id: int | None = None  # what the typography layer read, if anything
    trustmark_payload: str | None = None


class LeakMatchOut(BaseModel):
    leak_q_index: int
    leak_text: str
    question_id: str
    question_code: str | None = None  # display code (PHY-017); decoys show as DEC-..
    family_id: str
    variant_index: int | None = None
    option_perm: list[int] | None = None
    similarity: float
    guessability: float
    is_decoy_hit: bool
    lang: str = "en"  # "hi": matched a translator's Hindi version


class Leak(LeakSummary):
    verdict: Verdict | None = None  # type: ignore[assignment]  # full verdict with its reason
    error: str | None = None
    leak_questions: int | None = None  # how many questions the splitter found
    engine: str | None = None  # matcher engine: tfidf | embedding
    order_set: str | None = None  # booklet set whose question order the page follows
    sha256: str
    phash: str | None = None
    file_url: str | None = None
    ocr_text: str | None = None
    decoded: Decoded = Decoded()
    booklet: Booklet | None = None
    matches: list[LeakMatchOut] = []
