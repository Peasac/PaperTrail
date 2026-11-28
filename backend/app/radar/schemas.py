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


class Decoded(BaseModel):
    qr_valid: bool | None = None
    booklet_id: int | None = None
    trustmark_payload: str | None = None


class LeakMatchOut(BaseModel):
    leak_q_index: int
    leak_text: str
    question_id: str
    family_id: str
    variant_index: int | None = None
    option_perm: list[int] | None = None
    similarity: float
    guessability: float
    is_decoy_hit: bool


class Leak(LeakSummary):
    sha256: str
    phash: str | None = None
    file_url: str | None = None
    ocr_text: str | None = None
    decoded: Decoded = Decoded()
    booklet: Booklet | None = None
    matches: list[LeakMatchOut] = []
