"""Candidate booklets. Owner: P2. Contracts from PLAN section 5.

Candidates never get different questions: booklets differ only in hidden ID
layers and set order (CLAUDE.md rule 6).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.schemas import Booklet


def lookup_booklet(db: Session, booklet_id: int) -> Booklet | None:
    raise NotImplementedError("STUB(P2): lookup_booklet")


def render_booklet_page(db: Session, booklet_id: int, page: int = 1) -> bytes:
    """PNG of one booklet page (QR + set order), for LeakWatch feed images and Red Team."""
    raise NotImplementedError("STUB(P2): render_booklet_page")
