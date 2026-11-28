"""SealChain request/response models (PLAN section 4.3). Owner: P1."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.core.schemas import Alert, Handler, PacketStatus, Scan, UtcDatetime


class GenerateIn(BaseModel):
    paper_id: str
    envelopes_per_container: int = Field(5, ge=1, le=50)


class GeneratedPacket(BaseModel):
    packet_id: str
    type: Literal["envelope", "container"]
    parent_id: str | None = None
    centre_id: str


class GenerateOut(BaseModel):
    packets: list[GeneratedPacket]
    labels_pdf_url: str


class StatusOut(BaseModel):
    now: UtcDatetime
    packets: list[PacketStatus]


class PacketDetail(PacketStatus):
    scans: list[Scan]
    handlers: list[Handler]


class ScanOut(BaseModel):
    scan_id: str
    packet_id: str | None = None
    sig_valid: bool
    checkpoint_name: str | None = None
    late_sync: bool
    device_time_trusted: bool = True
    alerts_raised: list[Alert]


class ScanRow(Scan):
    """A scan with its packet, for the HQ map's scan list."""

    packet_id: str | None = None


class AckIn(BaseModel):
    note: str | None = Field(None, max_length=500)


# --------------------------------------------------------------------------- press packing


class PackIn(BaseModel):
    qr_payload: str = Field(max_length=200)


class PackDemoIn(BaseModel):
    kind: Literal["next", "other", "again", "forged", "rest"]


class PackScanRow(BaseModel):
    id: str
    booklet_id: int | None = None
    result: str
    result_label: str
    ok: bool
    at: datetime


class PackOut(BaseModel):
    scan: PackScanRow
    message: str
    packed: int
    planned: int


class StationOut(BaseModel):
    envelope_id: str
    status: str
    planned: int
    packed: int
    sealed: bool
    packed_at: datetime | None = None
    missing: list[int]
    recent: list[PackScanRow]


class EnvelopeRow(BaseModel):
    envelope_id: str
    status: str
    planned: int
    packed: int
    sealed: bool


# --------------------------------------------------------------------------- driver tracking

TRIP_STATE_LABELS = {
    "moving": "Moving",
    "stopped": "Stopped too long",
    "off_route": "Off route",
    "silent": "Tracking lost",
    "not_tracked": "Phone not reporting",
    "ended": "Arrived",
}


class TripPoint(BaseModel):
    lat: float
    lng: float
    at: UtcDatetime


class TripOut(BaseModel):
    id: str
    packet_id: str
    driver_code: str
    from_name: str
    to_name: str
    to_site: str  # site code of the destination (C214)
    from_lat: float
    from_lng: float
    to_lat: float
    to_lng: float
    started_at: UtcDatetime
    ended_at: UtcDatetime | None = None
    status: Literal["active", "ended"]
    state: Literal["moving", "stopped", "off_route", "silent", "not_tracked", "ended"]
    state_label: str
    points: int
    last: TripPoint | None = None
    silent_min: float | None = None
    trail: list[list[float]]  # [lat, lng], thinned to at most 150 points


class FixIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0, le=10000)
    at: UtcDatetime | None = None  # when the phone took the fix


class PingsIn(BaseModel):
    fixes: list[FixIn] = Field(min_length=1, max_length=500)
    packet_ids: list[str] | None = None  # the packets in the van; default: every open trip


class PingsOut(BaseModel):
    trips: list[str]  # packet ids the fixes were attached to
    alerts_raised: list[Alert]
