"""Every table in PaperTrail (guide section 7). Owner: P1.

Need a column? Ask P1; P1 adds it here plus an Alembic migration in the same PR.

Conventions:
- `id` columns are UUIDs unless noted (packets use human IDs like E-4471,
  booklets use 32-bit integers, ledger events use a bigint sequence).
- All timestamps are timezone-aware UTC. Fill them from `app.core.clock.now()`.
- JSON columns use JSONB on PostgreSQL and JSON on SQLite.
- Question and variant content is only ever stored encrypted (AES-GCM).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.clock import now

JSONType = JSON().with_variant(JSONB(), "postgresql")

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONType,
        list[Any]: JSONType,
        uuid.UUID: Uuid,
    }


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# --------------------------------------------------------------------------- people, places


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(16), unique=True)  # T-07, HQ-01
    display_name: Mapped[str] = mapped_column(String(80))  # synthetic only
    # setter|moderator|translator|printer|controller|official|investigator|admin
    role: Mapped[str] = mapped_column(String(16), index=True)
    subject: Mapped[str | None] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Site(Base):
    """Press, warehouse or exam centre. Added: guide section 7 had no table for these."""

    __tablename__ = "sites"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(16), unique=True)  # PRESS-1, WH-1, C212
    name: Mapped[str] = mapped_column(String(80))  # fictional
    kind: Mapped[str] = mapped_column(String(16))  # press|warehouse|centre|hq
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    site_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sites.id"))
    name: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str] = mapped_column(String(80))
    fingerprint_hash: Mapped[str] = mapped_column(String(64))
    registered_at: Mapped[datetime] = mapped_column(default=now)


class AccessSession(Base):
    """A view session in the setting room. Table name `sessions` (guide section 7)."""

    __tablename__ = "sessions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    device_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("devices.id"))
    room_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rooms.id"))
    token: Mapped[str] = mapped_column(String(64), unique=True)  # opaque session DNA token
    started_at: Mapped[datetime] = mapped_column(default=now)
    ended_at: Mapped[datetime | None]
    ip_hash: Mapped[str | None] = mapped_column(String(64))


class Exam(Base):
    """Added: `papers.exam_id` needed something to point at."""

    __tablename__ = "exams"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # DEMO-2026
    name: Mapped[str] = mapped_column(String(120))
    starts_at: Mapped[datetime]


# --------------------------------------------------------------------------- ExposureGuard (P2)


class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    stage: Mapped[str] = mapped_column(String(16))  # set|moderate|translate|print
    subject: Mapped[str] = mapped_column(String(32))
    block_id: Mapped[str] = mapped_column(String(32))
    window_start: Mapped[datetime]
    window_end: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(16), default="active")  # active|blocked|ended


class AccessEvent(Base):
    __tablename__ = "access_events"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    question_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("questions.id"), index=True)
    action: Mapped[str] = mapped_column(String(16))  # view|edit|approve|translate|export_attempt
    allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[str | None] = mapped_column(String(120))
    dwell_ms: Mapped[int | None] = mapped_column(Integer)
    at: Mapped[datetime] = mapped_column(default=now, index=True)


class RoughSheet(Base):
    __tablename__ = "rough_sheets"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    serial: Mapped[str] = mapped_column(String(24), unique=True)
    issued_to: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    issued_at: Mapped[datetime] = mapped_column(default=now)
    returned_at: Mapped[datetime | None]


# --------------------------------------------------------------------------- question bank (P2)


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(16), unique=True)  # PHY-017 (display only)
    family_id: Mapped[str] = mapped_column(String(24), index=True)  # PHY-F012
    block_id: Mapped[str | None] = mapped_column(String(16), index=True)  # PHY-B03 (None: decoys)
    subject: Mapped[str] = mapped_column(String(32), index=True)
    topic: Mapped[str] = mapped_column(String(64))
    difficulty: Mapped[int] = mapped_column(Integer)  # 1-5
    marks: Mapped[int] = mapped_column(Integer, default=4)
    is_decoy: Mapped[bool] = mapped_column(Boolean, default=False)
    decoy_owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # encrypted JSON {text, options, answer, numbers}; see core.security.encrypt_question
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)  # added: per-question key, wrapped
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


class Variant(Base):
    """Expert-approved version of a question. Content is encrypted like questions
    (changed from guide: no plaintext text/options/numbers columns)."""

    __tablename__ = "variants"
    __table_args__ = (UniqueConstraint("question_id", "variant_index"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("questions.id"), index=True)
    variant_index: Mapped[int] = mapped_column(Integer)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)  # {text, options, answer, numbers}
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)
    sign_off_required: Mapped[bool] = mapped_column(Boolean, default=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None]


class CodebookEntry(Base):
    __tablename__ = "codebook"
    __table_args__ = (UniqueConstraint("user_id", "question_id"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("questions.id"))
    variant_index: Mapped[int] = mapped_column(Integer)
    option_perm: Mapped[list[Any]] = mapped_column()  # e.g. [2, 0, 3, 1]


# --------------------------------------------------------------------------- papers (P2)


class Paper(Base):
    __tablename__ = "papers"
    __table_args__ = (UniqueConstraint("exam_id", "version"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    exam_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exams.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|signed|revoked
    question_ids: Mapped[list[Any]] = mapped_column()  # list of question UUID strings
    worst_exposure_pct: Mapped[float | None] = mapped_column(Float)
    worst_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    parent_paper_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("papers.id"))
    signed_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=now)


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (UniqueConstraint("object_type", "object_id", "approver_id"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    object_type: Mapped[str] = mapped_column(String(24))  # paper|name_reveal|...
    object_id: Mapped[str] = mapped_column(String(64), index=True)
    approver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(16))  # approve|reject
    note: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(default=now)


class Quarantine(Base):
    """Added: backs GET /phoenix/quarantine."""

    __tablename__ = "quarantines"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("questions.id"), unique=True)
    family_id: Mapped[str] = mapped_column(String(24), index=True)
    reason: Mapped[str] = mapped_column(Text)
    leak_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leak_items.id"))
    by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(default=now)


class Identity(Base):
    """Who an insider code stands for, encrypted like questions. Shown only after a
    name reveal is approved by two officials (guide module 8, privacy). Synthetic."""

    __tablename__ = "identities"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)


class Translation(Base):
    """A question version in another language (Hindi), written by the block's translator.
    Encrypted like questions: {text, options}. variant_index 0 for single-version items."""

    __tablename__ = "translations"
    __table_args__ = (UniqueConstraint("question_id", "variant_index", "lang"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("questions.id"), index=True)
    variant_index: Mapped[int] = mapped_column(Integer, default=0)
    lang: Mapped[str] = mapped_column(String(8))  # hi
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)
    translated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


class Handoff(Base):
    """A signed handoff receipt for one question block: the sender records what they
    passed on (a hash of the sealed content), the receiver confirms the same hash.
    stage: to_translator (setter -> translator) | to_approver (translator -> approver).
    status: sent | received | returned (content changed after sending)."""

    __tablename__ = "handoffs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    block_id: Mapped[str] = mapped_column(String(16), index=True)
    stage: Mapped[str] = mapped_column(String(16))
    from_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    items: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="sent")
    sent_at: Mapped[datetime]
    sent_seq: Mapped[int] = mapped_column(BigInteger)
    received_at: Mapped[datetime | None]
    received_seq: Mapped[int | None] = mapped_column(BigInteger)


class NameReveal(Base):
    """A request to see who is behind a code. Two officials must approve."""

    __tablename__ = "name_reveals"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    target_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    leak_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leak_items.id"))
    reason: Mapped[str] = mapped_column(Text)
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|approved|rejected
    created_at: Mapped[datetime] = mapped_column(default=now)
    decided_at: Mapped[datetime | None]


class Booklet(Base):
    __tablename__ = "booklets"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # 32-bit
    paper_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("papers.id"), index=True)
    set_code: Mapped[str] = mapped_column(String(2))  # A-D
    centre_site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"))
    room: Mapped[str] = mapped_column(String(16))
    envelope_id: Mapped[str] = mapped_column(ForeignKey("packets.id"), index=True)
    printed_at: Mapped[datetime] = mapped_column(default=now)
    qr_payload: Mapped[str] = mapped_column(String(96))


# --------------------------------------------------------------------------- SealChain (P1)


class Packet(Base):
    __tablename__ = "packets"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # E-4471, C-01
    type: Mapped[str] = mapped_column(String(16))  # envelope|container
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("packets.id"), index=True)
    paper_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("papers.id"))
    centre_site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"), index=True)
    qr_payload: Mapped[str] = mapped_column(String(96))
    # at_press|in_transit|at_centre|opened (alert state is derived, not stored)
    status: Mapped[str] = mapped_column(String(16), default="at_press")
    created_at: Mapped[datetime] = mapped_column(default=now)
    # press packing: every planned booklet scanned in, then the envelope sealed
    packed_at: Mapped[datetime | None]
    packed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class PackScan(Base):
    """One booklet QR scanned at the press packing station.
    result: packed | wrong_envelope | duplicate | bad_qr | sealed."""

    __tablename__ = "pack_scans"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    envelope_id: Mapped[str] = mapped_column(ForeignKey("packets.id"), index=True)
    booklet_id: Mapped[int | None] = mapped_column(BigInteger)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(default=now)
    result: Mapped[str] = mapped_column(String(16))


class Trip(Base):
    """A driver carrying a packet between two checkpoints at different sites. Opens when
    the driver scans the packet out (e.g. "Leave warehouse"), closes at its next scan.
    status: active | ended."""

    __tablename__ = "trips"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    packet_id: Mapped[str] = mapped_column(ForeignKey("packets.id"), index=True)
    driver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    from_checkpoint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("route_checkpoints.id"))
    to_checkpoint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("route_checkpoints.id"))
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(16), default="active")


class TripPing(Base):
    """One location report from the driver's phone during a trip."""

    __tablename__ = "trip_pings"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id"), index=True)
    at: Mapped[datetime]  # when the phone took the fix
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float] = mapped_column(Float)
    server_time: Mapped[datetime] = mapped_column(default=now)


class RouteCheckpoint(Base):
    __tablename__ = "route_checkpoints"
    __table_args__ = (UniqueConstraint("packet_id", "seq"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    packet_id: Mapped[str] = mapped_column(ForeignKey("packets.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(64))  # "Leave press", "Open at centre"
    site_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sites.id"))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    radius_m: Mapped[float] = mapped_column(Float, default=150)
    window_start: Mapped[datetime]
    window_end: Mapped[datetime]
    required_scanners: Mapped[int] = mapped_column(Integer, default=1)
    kind: Mapped[str] = mapped_column(String(16), default="handoff")  # handoff|open


class Scan(Base):
    __tablename__ = "scans"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    packet_id: Mapped[str | None] = mapped_column(ForeignKey("packets.id"), index=True)
    checkpoint_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("route_checkpoints.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    device_id: Mapped[str] = mapped_column(String(64))  # browser-generated device label
    qr_payload: Mapped[str] = mapped_column(String(160))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float] = mapped_column(Float)
    device_time: Mapped[datetime]
    server_time: Mapped[datetime] = mapped_column(default=now, index=True)  # received at
    # when the scan happened: server time for live scans; for offline-queued scans the
    # phone's time moved onto the demo clock, if it is believable (see record_scan)
    scanned_at: Mapped[datetime] = mapped_column(default=now, index=True)
    device_time_trusted: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    photo_path: Mapped[str | None] = mapped_column(String(255))
    sig_valid: Mapped[bool] = mapped_column(Boolean)
    late_sync: Mapped[bool] = mapped_column(Boolean, default=False)
    queued_offline: Mapped[bool] = mapped_column(Boolean, default=False)


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    severity: Mapped[str] = mapped_column(String(8))  # amber|red
    packet_id: Mapped[str | None] = mapped_column(ForeignKey("packets.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    leak_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leak_items.id"))  # added
    message: Mapped[str] = mapped_column(Text)
    # added: stops the 30 s safety-net job raising the same alert again
    dedupe_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None]
    ack_note: Mapped[str | None] = mapped_column(Text)


# ---------------------------------------------------------------- LeakRadar / Attribution (P3)


class LeakItem(Base):
    __tablename__ = "leak_items"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    source: Mapped[str] = mapped_column(String(16))  # telegram|feed|tipline|upload|redteam
    source_ref: Mapped[str | None] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(255))
    text_input: Mapped[str | None] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    phash: Mapped[str | None] = mapped_column(String(32), index=True)
    ocr_text: Mapped[str | None] = mapped_column(Text)
    # added below: everything GET /leaks/{id} returns
    status: Mapped[str] = mapped_column(String(16), default="processing")  # processing|done|failed
    error: Mapped[str | None] = mapped_column(Text)
    duplicate_of: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leak_items.id"))
    decoded: Mapped[dict[str, Any]] = mapped_column(default=dict)  # qr_valid, booklet_id, ...
    booklet_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("booklets.id"))
    verdict: Mapped[str | None] = mapped_column(String(16))  # real|not_our_paper|inconclusive
    verdict_reason: Mapped[str | None] = mapped_column(Text)
    first_seen_at: Mapped[datetime] = mapped_column(default=now, index=True)


class LeakMatch(Base):
    __tablename__ = "leak_matches"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    leak_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("leak_items.id"), index=True)
    leak_q_index: Mapped[int] = mapped_column(Integer)
    leak_text: Mapped[str] = mapped_column(Text)
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("questions.id"))
    variant_index: Mapped[int | None] = mapped_column(Integer)
    option_perm: Mapped[list[Any] | None] = mapped_column()
    similarity: Mapped[float] = mapped_column(Float)
    guessability: Mapped[float] = mapped_column(Float)
    is_decoy_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    lang: Mapped[str] = mapped_column(String(8), default="en", server_default="en")


class AttributionRow(Base):
    __tablename__ = "attributions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    leak_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("leak_items.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    log10_lr: Mapped[float] = mapped_column(Float)
    coverage: Mapped[float] = mapped_column(Float)
    prior_mult: Mapped[float] = mapped_column(Float)
    contributions: Mapped[dict[str, Any]] = mapped_column(default=dict)  # added
    coalition_flag: Mapped[bool] = mapped_column(Boolean, default=False)  # added
    rank: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))  # lead|inconclusive
    created_at: Mapped[datetime] = mapped_column(default=now)


class Tip(Base):
    """Added: tipline receipts (POST /tipline)."""

    __tablename__ = "tips"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    receipt_id: Mapped[str] = mapped_column(String(16), unique=True)
    leak_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leak_items.id"))
    note: Mapped[str | None] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(default=now)


class WatchSource(Base):
    """Added: per-source cursor and health for LeakWatch (GET /watch/status)."""

    __tablename__ = "watch_sources"
    name: Mapped[str] = mapped_column(String(24), primary_key=True)  # telegram|feed|tipline
    cursor: Mapped[str | None] = mapped_column(String(255))
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None]
    last_error: Mapped[str | None] = mapped_column(Text)


class RedTeamRun(Base):
    """Added: stored attack, Monte Carlo and calibration results for the results slide."""

    __tablename__ = "redteam_runs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    kind: Mapped[str] = mapped_column(String(16))  # attack|montecarlo|calibrate
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    result: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(default=now)


# --------------------------------------------------------------------------- ledger (P1)


class LedgerEvent(Base):
    """Append-only. Application code never UPDATEs or DELETEs these rows
    (only POST /demo/tamper, and only when DEMO_MODE=true)."""

    __tablename__ = "ledger_events"
    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    at: Mapped[datetime]
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # no FK: the log outlives rows
    type: Mapped[str] = mapped_column(String(48), index=True)
    object_type: Mapped[str] = mapped_column(String(32))
    object_id: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)
    signature: Mapped[str] = mapped_column(String(96))  # base64 Ed25519

    __table_args__ = (Index("ix_ledger_events_object", "object_type", "object_id"),)


class Checkpoint(Base):
    __tablename__ = "checkpoints"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    from_seq: Mapped[int] = mapped_column(BigInteger)
    to_seq: Mapped[int] = mapped_column(BigInteger, unique=True)
    merkle_root: Mapped[str] = mapped_column(String(64))
    signature: Mapped[str] = mapped_column(String(96))
    created_at: Mapped[datetime] = mapped_column(default=now)
    sent_to_witness_at: Mapped[datetime | None]
    witness_ack: Mapped[str | None] = mapped_column(String(64))  # added: witness receipt id


class LegalHold(Base):
    """Added: records marked "do not delete" when a red alert fires (guide module 4).

    object_type: packet | scan | alert | leak_item | cctv_window. For cctv_window the
    object_id is "<site code>:<start ISO>/<end ISO>", the footage that must be kept.
    """

    __tablename__ = "legal_holds"
    __table_args__ = (UniqueConstraint("object_type", "object_id"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_uuid)
    object_type: Mapped[str] = mapped_column(String(16), index=True)
    object_id: Mapped[str] = mapped_column(String(96))
    reason: Mapped[str] = mapped_column(Text)
    alert_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("alerts.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


class AppState(Base):
    """Added: small key/value store (demo clock offset, calibrated values)."""

    __tablename__ = "app_state"
    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(default=dict)
