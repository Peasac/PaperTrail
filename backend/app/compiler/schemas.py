"""Risk Compiler request and response models. Owner: P2."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.schemas import Paper, UtcDatetime


class Range(BaseModel):
    min: float
    max: float


class CompileIn(BaseModel):
    exam_id: uuid.UUID | None = None  # default: the demo exam
    n_questions: int = Field(default=45, ge=3, le=180)
    blueprint: dict[str, Range] = Field(
        default_factory=lambda: {"Physics": Range(min=45, max=45)}  # a Physics-only paper
    )
    difficulty: Range = Field(default_factory=lambda: Range(min=2.0, max=2.6))
    cap_pct: float | None = Field(default_factory=lambda: settings.EXPOSURE_CAP_PCT, ge=1, le=100)
    new_min_pct: float = Field(default=30, ge=0, le=100)  # share written this cycle
    exclusions: list[uuid.UUID] = Field(default_factory=list)
    time_limit_s: float = Field(default=10, gt=0, le=60)


class UserShare(BaseModel):
    user_code: str
    role: str
    exposure_pct: float


class Baseline(BaseModel):
    worst_exposure_pct: float
    p90_worst_exposure_pct: float | None = None
    draws: int | None = None


class CompileOut(BaseModel):
    paper: Paper
    per_user: list[UserShare]
    baselines: dict[str, Baseline]
    solve_ms: int
    solver_status: str
    cap_pct: float | None


class PaperQuestion(BaseModel):
    question_id: str
    code: str
    subject: str
    topic: str
    difficulty: int
    marks: int
    family_id: str
    quarantined: bool = False


class ApprovalRow(BaseModel):
    approver_code: str
    decision: Literal["approve", "reject"]
    note: str | None = None
    at: UtcDatetime


class CardCheck(BaseModel):
    key: str
    label: str
    ok: bool
    value: str


class ApprovalCard(BaseModel):
    """What an approver judges the paper by: numbers only, never question text."""

    checks: list[CardCheck]
    all_ok: bool
    cap_pct: float
    approvers: list[str]  # who may approve papers (two people)
    question_text_shown: bool = False
    content: str  # where the paper's text is: sealed, or opened once by the print job


class PaperDetail(Paper):
    questions: list[PaperQuestion]
    approvals: list[ApprovalRow]
    approvals_needed: int = 2
    parent_paper_id: str | None = None
    per_user: list[UserShare] = []
    baselines: dict[str, float] = {}  # worst exposure % of random / normal assembly at compile
    new_share_pct: float | None = None  # share of questions written this cycle
    card: ApprovalCard | None = None


class ApproveIn(BaseModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=500)


class ApproveOut(BaseModel):
    paper: Paper
    approvals: list[ApprovalRow]
    approvals_needed: int = 2
