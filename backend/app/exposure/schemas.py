"""ExposureGuard request and response models. Owner: P2."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.core.schemas import ApiModel, UtcDatetime

Stage = Literal["set", "moderate", "translate", "print"]
ASSIGNMENT_STATUS_LABELS = {
    "active": "Active",
    "ended": "Window ended",
    "blocked": "Refused by a rule",
}


class Assignment(ApiModel):
    id: str
    user_code: str
    stage: Stage
    subject: str
    block_id: str
    window_start: UtcDatetime
    window_end: UtcDatetime
    status: Literal["active", "ended", "blocked"]
    status_label: str


class AssignmentIn(BaseModel):
    user_code: str
    stage: Stage
    subject: str
    block_id: str
    window_start: UtcDatetime
    window_end: UtcDatetime


class AssignmentOut(BaseModel):
    assignment: Assignment
    projected_exposure_pct: float


class BlockInfo(BaseModel):
    block_id: str
    subject: str
    questions: int
    families: int
    holders: list[str]


class ProjectionOut(BaseModel):
    user_code: str
    block_id: str | None
    current_pct: float
    projected_pct: float
    cap_pct: float


class InsiderProjection(BaseModel):
    user_code: str
    role: str
    subject: str | None
    projected_pct: float
    blocks: list[str]


class SessionIn(BaseModel):
    device_label: str = Field(min_length=1, max_length=80)
    room_id: uuid.UUID | None = None


class SessionOut(BaseModel):
    session_id: str
    token: str


class AccessIn(BaseModel):
    session_id: uuid.UUID
    question_id: uuid.UUID
    action: Literal["view", "edit", "approve", "translate", "export_attempt"]
    dwell_ms: int | None = Field(default=None, ge=0, le=86_400_000)


class AccessOut(BaseModel):
    allowed: bool
    event_id: str
    reason: str | None = None


class MatrixOut(BaseModel):
    seen: dict[str, list[str]]
    paper_share: dict[str, float] | None = None


class GraphNode(BaseModel):
    id: str
    type: Literal["person", "question", "session", "device", "room"]
    label: str
    role: str | None = None
    subject: str | None = None
    decoy: bool | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    type: str


class GraphOut(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class RoughIssueIn(BaseModel):
    user_code: str
    count: int = Field(ge=1, le=50)


class RoughIssueOut(BaseModel):
    serials: list[str]


class RoughReturnIn(BaseModel):
    user_code: str
    serials: list[str]


class RoughSheet(ApiModel):
    serial: str
    user_code: str
    issued_at: UtcDatetime
    returned_at: UtcDatetime | None = None
    status: Literal["out", "returned"]
    status_label: str


class BehaviourFeatures(BaseModel):
    dwell_ratio: float
    off_hours_share: float
    new_devices: float
    out_of_scope: float
    export_attempts: float


class BehaviourScore(BaseModel):
    user_code: str
    role: str
    score_0_1: float
    features: BehaviourFeatures


class WorkspaceQuestion(BaseModel):
    question_id: str
    code: str
    block_id: str | None
    topic: str
    text: str
    options: list[str]
    # translators: their Hindi version of the same item (same option order)
    text_hi: str | None = None
    options_hi: list[str] | None = None


class Workspace(BaseModel):
    """What an insider sees in the Question Workspace (their own copy, with overlay)."""

    user_code: str
    role: str
    stage: str | None
    session_id: str
    session_ref: str
    overlay_text: str
    window_open: bool
    window_label: str
    assignments: list[Assignment]
    questions: list[WorkspaceQuestion]
    rough_sheets: list[RoughSheet]
