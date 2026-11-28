"""Attribution Engine (module 6). Owner: P3. Contract from PLAN section 5."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.attribution.schemas import Attribution


def attribute(db: Session, leak_id: uuid.UUID) -> Attribution:
    """Rank insiders by likelihood ratio (guide 8.3). Status `lead` only when the top
    log10_lr >= tau and coverage >= 0.8; otherwise `inconclusive` with the top 3."""
    raise NotImplementedError("STUB(P3): attribute")
