"""Name reveal models."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.core.schemas import UtcDatetime

STATUS_LABELS = {
    "pending": "Waiting for 2 officials",
    "approved": "Approved by 2 officials",
    "rejected": "Rejected",
}


class RevealIn(BaseModel):
    user_code: str
    reason: str = Field(min_length=10, max_length=500)
    leak_id: uuid.UUID | None = None


class DecideIn(BaseModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=500)


class RevealDecision(BaseModel):
    approver_code: str
    decision: Literal["approve", "reject"]
    note: str | None = None
    at: UtcDatetime


class Reveal(BaseModel):
    id: str
    user_code: str
    reason: str
    leak_id: str | None = None
    requested_by: str
    status: Literal["pending", "approved", "rejected"]
    status_label: str
    approvals: list[RevealDecision]
    approvals_needed: int = 2
    created_at: UtcDatetime
    decided_at: UtcDatetime | None = None


class IdentityOut(BaseModel):
    user_code: str
    staff_id: str
    name: str
    unit: str
    engagement: str
    contact: str
    note: str = "Synthetic record. Every view of it is written to the ledger."
