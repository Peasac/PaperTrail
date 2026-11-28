"""Insider copies. Owner: P2. Contract from PLAN section 5."""

from __future__ import annotations

from typing import Literal

from sqlalchemy.orm import Session


def render_copy(db: Session, user_code: str, fmt: Literal["text", "png", "pdf"]) -> bytes | str:
    """The insider's own copy (their codeword of variants plus decoys). Used by the Red Team."""
    raise NotImplementedError("STUB(P2): render_copy")
