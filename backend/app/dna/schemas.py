"""PaperDNA models used across modules. Owner: P2."""

from __future__ import annotations

from pydantic import BaseModel


class VariantContent(BaseModel):
    """One decrypted version of a question. `k = len(variants_for(...))`."""

    question_id: str
    variant_index: int
    text: str
    options: list[str]
    answer: int  # index into options
    numbers: list[float]
    sign_off_required: bool = True


class MatchTarget(BaseModel):
    """Plain-text matching target for LeakRadar: every real question, variant and decoy."""

    question_id: str
    family_id: str
    variant_index: int | None  # None for questions without variants
    text: str
    options: list[str]
    numbers: list[float]
    is_decoy: bool
    lang: str = "en"  # "hi": a translator's Hindi version of the same question and version
