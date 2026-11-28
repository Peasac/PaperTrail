"""PaperDNA codebook (guide 8.2). Owner: P2. Contracts from PLAN section 5."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.dna.schemas import VariantContent


def codebook(db: Session) -> dict[str, dict[uuid.UUID, tuple[int, list[int]]]]:
    """user_code -> {question_id: (variant_index, option_perm)}."""
    raise NotImplementedError("STUB(P2): codebook")


def variants_for(db: Session, question_id: uuid.UUID) -> list[VariantContent]:
    raise NotImplementedError("STUB(P2): variants_for")


def decoy_owner(db: Session, question_id: uuid.UUID) -> str | None:
    """user_code of the only insider who saw this decoy, or None if not a decoy."""
    raise NotImplementedError("STUB(P2): decoy_owner")
