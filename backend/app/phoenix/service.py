"""Phoenix (module 7). Owner: P2. Contract from PLAN section 5."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session


def quarantine(
    db: Session, question_ids: list[uuid.UUID], reason: str, leak_id: uuid.UUID | None
) -> list[uuid.UUID]:
    """Quarantine these questions and their whole families. Returns every quarantined id.
    Writes `phoenix.quarantine` ledger events."""
    raise NotImplementedError("STUB(P2): quarantine")
