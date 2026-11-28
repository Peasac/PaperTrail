"""Question bank access. Owner: P2. Contract from PLAN section 5 (needed by P3 at H8)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.dna.schemas import MatchTarget


def match_corpus(db: Session) -> list[MatchTarget]:
    """Every real question, every variant and every decoy as decrypted plain text."""
    raise NotImplementedError("STUB(P2): match_corpus")
