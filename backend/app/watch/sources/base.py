"""Shared shape for LeakWatch items. Owner: P3."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

KEYWORDS = ["leak", "paper", "guess", "question", "neet", "पेपर", "लीक", "pepar"]


@dataclass
class LeakItemIn:
    source: str  # feed | telegram | tipline
    source_ref: str
    posted_at: datetime
    text: str
    data: bytes | None = None  # image or PDF attachment


def interesting(text: str, has_file: bool) -> bool:
    """Keyword filter (English and Hindi); anything with an attachment is checked too."""
    t = text.lower()
    return has_file or any(k in t for k in KEYWORDS)
