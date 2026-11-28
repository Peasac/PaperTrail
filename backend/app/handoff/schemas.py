"""Handoff request and response shapes."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Stage = Literal["to_translator", "to_approver"]
STAGE_LABELS = {
    "to_translator": "Setter to translator",
    "to_approver": "Translator to approver",
}
STATUS_LABELS = {
    "sent": "Sent, awaiting receipt",
    "received": "Received, hashes match",
    "returned": "Returned: content changed after sending",
}


class HandoffRow(BaseModel):
    id: str
    block_id: str
    stage: Stage
    stage_label: str
    from_code: str
    to_code: str
    items: int
    content_hash: str
    status: Literal["sent", "received", "returned"]
    status_label: str
    sent_at: datetime
    sent_seq: int
    received_at: datetime | None = None
    received_seq: int | None = None


class CanSend(BaseModel):
    block_id: str
    stage: Stage
    to_code: str


class HandoffsOut(BaseModel):
    rows: list[HandoffRow]
    can_send: list[CanSend]  # what the caller may hand on next
    blocks_total: int
    blocks_ready: list[str]  # received by an approver: these enter the compile pool
    approvers: list[str]
    # whole-chain counts (everyone sees these; rows are only the caller's own)
    received: dict[str, int] = {}  # stage -> blocks received
    awaiting: dict[str, int] = {}  # stage -> blocks sent, not yet received


class SendIn(BaseModel):
    block_id: str = Field(max_length=16)
    to_code: str | None = Field(default=None, max_length=16)  # default: the next holder


class ReceiveOut(BaseModel):
    handoff: HandoffRow
    ok: bool
    message: str
