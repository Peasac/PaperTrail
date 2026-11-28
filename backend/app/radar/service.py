"""LeakRadar service (module 5). Owner: P3. Contracts from PLAN section 5."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.radar.schemas import Leak


def ingest(db: Session, source: str, data: bytes | str, source_ref: str | None) -> uuid.UUID:
    """Store a leak (file bytes or text), its SHA-256 and perceptual hash; return leak_id."""
    raise NotImplementedError("STUB(P3): ingest")


def process_leak(db: Session, leak_id: uuid.UUID) -> Leak:
    """OCR, split, match, variants, guessability, verdict. Used by LeakWatch and Red Team."""
    raise NotImplementedError("STUB(P3): process_leak")


def leak_clock(db: Session) -> dict[str, Any]:
    """{first_seen_at, first_lead_at} for the Command Centre Leak Clock."""
    raise NotImplementedError("STUB(P3): leak_clock")
