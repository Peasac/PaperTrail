"""SealChain request/response models (PLAN section 4.3). Owner: P1."""

from __future__ import annotations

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
