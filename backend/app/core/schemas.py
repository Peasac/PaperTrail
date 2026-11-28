"""Shared response models (PLAN section 5, "Shared Pydantic models"). Owner: P1.

These shapes are the contract between modules and with the frontend
(`npm run gen:api` turns them into TypeScript). Change them only together with
PLAN.md. Module-only models live in each module's `schemas.py`.

Every status the UI shows comes with a `*_label` text so colour is never the
only signal (CLAUDE.md rule 8).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, PlainSerializer

from app.core.clock import to_utc


def _iso_z(dt: datetime) -> str:
    return to_utc(dt).strftime("%Y-%m-%dT%H:%M:%SZ")


UtcDatetime = Annotated[datetime, PlainSerializer(_iso_z, return_type=str, when_used="json")]
"""Datetime that always serialises as `2026-12-05T06:30:00Z`."""


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- errors


class RuleViolation(ApiModel):
    """Body of `detail` for 409 rule-blocked responses."""

    rule: str
    message: str
    extra: dict[str, Any] | None = None


# --------------------------------------------------------------------------- people

Role = Literal[
    "setter",
    "moderator",
    "translator",
    "printer",
    "controller",
    "official",
    "investigator",
    "admin",
]


class User(ApiModel):
    id: str
    code: str
    display_name: str
    role: Role
    subject: str | None = None
    active: bool


# --------------------------------------------------------------------------- SealChain

AlertKind = Literal[
    "missed_scan",
    "opening_not_scanned",
    "opened_early",
    "wrong_place",
    "duplicate_qr",
    "unpacked_dispatch",
    "vehicle_stopped",
    "off_route",
    "tracking_lost",
    "single_official",
    "invalid_signature",
    "rough_sheet_mismatch",
    "leak_match",
]
Severity = Literal["amber", "red"]
SEVERITY_LABELS: dict[str, str] = {"amber": "Amber: check now", "red": "Red: urgent"}

PacketStatusCode = Literal["at_press", "in_transit", "at_centre", "opened", "alert"]
PACKET_STATUS_LABELS: dict[str, str] = {
    "at_press": "At press",
    "in_transit": "In transit",
    "at_centre": "At centre",
    "opened": "Opened",
    "alert": "Alert",
}


class Alert(ApiModel):
    id: str
    kind: AlertKind
    severity: Severity
    severity_label: str
    packet_id: str | None = None
    user_code: str | None = None
    leak_id: str | None = None
    message: str
    created_at: UtcDatetime
    acknowledged_by: str | None = None  # user code


class RouteStop(ApiModel):
    seq: int
    name: str
    lat: float
    lng: float
    radius_m: float
    window_start: UtcDatetime
    window_end: UtcDatetime
    kind: Literal["handoff", "open"]
    required_scanners: int
    done: bool


class LastScan(ApiModel):
    lat: float
    lng: float
    at: UtcDatetime
    checkpoint_name: str | None = None
    user_code: str


class NextCheckpoint(ApiModel):
    name: str
    window_start: UtcDatetime
    window_end: UtcDatetime


class PacketStatus(ApiModel):
    packet_id: str
    type: Literal["envelope", "container"]
    parent_id: str | None = None
    centre_id: str  # site code, e.g. C212
    centre_name: str
    status: PacketStatusCode
    status_label: str
    last_scan: LastScan | None = None
    next_checkpoint: NextCheckpoint | None = None
    route: list[RouteStop] = []


class Scan(ApiModel):
    id: str
    checkpoint_name: str | None = None
    user_code: str
    device_id: str
    lat: float
    lng: float
    accuracy_m: float
    device_time: UtcDatetime
    server_time: UtcDatetime  # received at
    scanned_at: UtcDatetime  # when the scan happened (offline scans: the phone's time)
    device_time_trusted: bool = True  # False: offline scan whose phone time was not believable
    sig_valid: bool
    late_sync: bool
    photo_url: str | None = None


class Handler(ApiModel):
    user_code: str
    role: Role
    first_scan_at: UtcDatetime
    last_scan_at: UtcDatetime
    checkpoint_names: list[str]


# --------------------------------------------------------------------------- PaperDNA / Compiler


class Booklet(ApiModel):
    booklet_id: int
    paper_id: str
    set_code: str
    centre_id: str
    centre_name: str
    room: str
    envelope_id: str
    printed_at: UtcDatetime


PaperStatusCode = Literal["draft", "signed", "revoked"]
PAPER_STATUS_LABELS: dict[str, str] = {
    "draft": "Draft: needs 2 approvals",
    "signed": "Signed",
    "revoked": "Revoked",
}


class Paper(ApiModel):
    id: str
    exam_id: str
    version: int
    status: PaperStatusCode
    status_label: str
    question_ids: list[str]
    worst_exposure_pct: float | None = None
    worst_user_code: str | None = None
    signed_hash: str | None = None
    created_at: UtcDatetime


# --------------------------------------------------------------------------- ledger


class LedgerEvent(ApiModel):
    seq: int
    at: str  # canonical ISO with microseconds, exactly what was hashed
    actor_code: str | None = None
    type: str
    object_type: str
    object_id: str
    payload: dict[str, Any]
    prev_hash: str
    hash: str
    signature: str


class Checkpoint(ApiModel):
    id: str
    from_seq: int
    to_seq: int
    merkle_root: str
    signature: str
    sent_to_witness_at: UtcDatetime | None = None
    witness_ack: str | None = None


class CheckpointCheck(ApiModel):
    ok: bool
    total: int
    last: Checkpoint | None = None
    witness_reachable: bool | None = None
    first_bad_checkpoint_to_seq: int | None = None
    reason: str | None = None


class LegalHold(ApiModel):
    id: str
    object_type: Literal["packet", "scan", "alert", "leak_item", "cctv_window"]
    object_id: str
    reason: str
    alert_id: str | None = None
    created_at: UtcDatetime


class VerifyResult(ApiModel):
    ok: bool
    checked: int
    first_bad_seq: int | None = None
    reason: str | None = None
    checkpoints: CheckpointCheck
