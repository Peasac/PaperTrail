"""Attribution models (PLAN section 4.7). Owner: P3.

Never accuse: the output is a ranked list of leads or "inconclusive", and the
notice below is always shown with it (CLAUDE.md rule 2).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.core.schemas import Booklet, Handler, PacketStatus

NOTICE: Literal["Lead only. Acting on a person needs a second, independent piece of evidence."] = (
    "Lead only. Acting on a person needs a second, independent piece of evidence."
)
STATUS_LABELS = {"lead": "Lead: needs second evidence", "inconclusive": "Inconclusive"}


class Contributions(BaseModel):
    variants_log10: float
    option_order_log10: float
    decoy_log10: float
    prior_log10: float


class RankedLead(BaseModel):
    rank: int
    user_code: str
    log10_lr: float
    coverage: float
    prior_mult: float
    coalition_flag: bool
    contributions: Contributions


class BookletChain(BaseModel):
    booklet: Booklet
    envelope: PacketStatus
    handlers: list[Handler]


class Attribution(BaseModel):
    leak_id: str
    status: Literal["lead", "inconclusive"]
    status_label: str
    tau_log10: float | None
    notice: Literal[
        "Lead only. Acting on a person needs a second, independent piece of evidence."
    ] = NOTICE
    ranked: list[RankedLead]
    booklet_chain: BookletChain | None = None
