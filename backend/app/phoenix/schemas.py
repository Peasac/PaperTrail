"""Phoenix request and response models. Owner: P2."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.core.schemas import Paper, UtcDatetime


class QuarantineIn(BaseModel):
    question_ids: list[uuid.UUID] = Field(min_length=1)
    include_family: bool = True
    reason: str = Field(min_length=3, max_length=500)
    leak_id: uuid.UUID | None = None


class QuarantineOut(BaseModel):
    quarantined: list[str]
    families: list[str]


class QuarantineRow(BaseModel):
    question_id: str
    code: str
    family_id: str
    subject: str
    reason: str
    leak_id: str | None = None
    on_signed_paper: bool
    at: UtcDatetime


class AdvisorInputs(BaseModel):
    spread: Literal["one_centre", "several_centres", "national"] = "one_centre"
    beneficiaries_identifiable: bool = True
    days_to_admission: int = Field(default=30, ge=0, le=365)


class RebuildIn(BaseModel):
    advisor_inputs: AdvisorInputs | None = None


Recommendation = Literal["replace", "score_out", "retest_centre", "full_cancellation", "postpone"]
RECOMMENDATION_LABELS = {
    "replace": "Replace the leaked items, don't cancel",
    "score_out": "Score out the affected items",
    "retest_centre": "Re-test the affected centre or shift",
    "full_cancellation": "Full cancellation",
    "postpone": "Postpone: no fair replacement exists",
}


class AdvisorScores(BaseModel):
    exposed_share: float
    spread: float
    source_position: float
    beneficiaries: float
    calendar_cost: float


class Advisor(BaseModel):
    recommendation: Recommendation
    recommendation_label: str
    scores: AdvisorScores
    explanation: str
    tests: list[str]


class CheckRow(BaseModel):
    rule: str
    ok: bool
    value: str


class BlueprintCheck(BaseModel):
    ok: bool
    details: list[CheckRow]


class Diff(BaseModel):
    removed: list[str]
    added: list[str]
    kept: int


class RebuildOut(BaseModel):
    new_paper: Paper | None
    old_paper: Paper
    diff: Diff
    blueprint_check: BlueprintCheck
    advisor: Advisor
