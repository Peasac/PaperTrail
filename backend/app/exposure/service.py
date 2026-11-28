"""ExposureGuard service (module 1). Owner: P2.

Cross-module contracts (PLAN section 5). Signatures are frozen; replace the
bodies. Other modules call only these functions.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session


def exposure_sets(db: Session) -> dict[str, set[uuid.UUID]]:
    """user_code -> question_ids that user has seen."""
    raise NotImplementedError("STUB(P2): exposure_sets")


def behaviour_scores(db: Session) -> dict[str, float]:
    """user_code -> anomaly score in 0..1 (IsolationForest, guide 8.4)."""
    raise NotImplementedError("STUB(P2): behaviour_scores")


def worst_exposure_pct(db: Session, paper_id: uuid.UUID) -> float:
    """Highest share of this paper's marks that any one insider has seen (for /summary)."""
    raise NotImplementedError("STUB(P2): worst_exposure_pct")
