"""SealChain routes (PLAN section 4.3). Owner: P1."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core import clock
from app.core.schemas import Alert
from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.seals import generator, service
from app.seals.alerts import alert_schema
from app.seals.schemas import (
    AckIn,
    GeneratedPacket,
    GenerateIn,
    GenerateOut,
    PacketDetail,
    ScanOut,
    ScanRow,
    StatusOut,
)

router = APIRouter(tags=["seals"])
HQ = ("official", "investigator", "admin")


@router.post("/packets/generate", response_model=GenerateOut, status_code=201)
def generate_packets(
    body: GenerateIn,
    user: models.User = require_role("admin", "printer"),
    db: Session = Depends(get_db),
) -> GenerateOut:
    paper = db.get(models.Paper, uuid.UUID(body.paper_id)) if body.paper_id else None
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    exam = db.get(models.Exam, paper.exam_id)
    assert exam is not None
    try:
        packets = generator.create_chain(
            db, clock.to_utc(exam.starts_at), paper.id, user.id, body.envelopes_per_container
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    sites = {p.centre_site_id: db.get(models.Site, p.centre_site_id) for p in packets}
    return GenerateOut(
        packets=[
            GeneratedPacket(
                packet_id=p.id,
                type=p.type,  # type: ignore[arg-type]
                parent_id=p.parent_id,
                centre_id=sites[p.centre_site_id].code,  # type: ignore[union-attr]
            )
            for p in packets
        ],
        labels_pdf_url=f"/api/packets/labels.pdf?paper_id={paper.id}",
    )


@router.get("/packets/labels.pdf", response_class=Response)
def labels(
    paper_id: str | None = None,
    _: models.User = require_role("admin", "printer"),
    db: Session = Depends(get_db),
) -> Response:
    pdf = service.labels_pdf(db, uuid.UUID(paper_id) if paper_id else None)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="papertrail-labels.pdf"'},
    )


@router.get("/packets/status", response_model=StatusOut)
def packets_status(_: models.User = require_role(*HQ), db: Session = Depends(get_db)) -> StatusOut:
    return StatusOut(now=clock.now(), packets=service.all_statuses(db))


@router.get("/packets/{packet_id}", response_model=PacketDetail)
def packet_detail(
    packet_id: str, _: models.User = require_role(*HQ), db: Session = Depends(get_db)
) -> PacketDetail:
    try:
        ps = service.packet_status(db, packet_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return PacketDetail(
        **ps.model_dump(),
        scans=service.packet_scans(db, packet_id),
        handlers=service.handlers_for_packet(db, packet_id),
    )


@router.post("/scans", response_model=ScanOut)
def create_scan(
    qr_payload: str = Form(..., max_length=160),
    lat: float = Form(..., ge=-90, le=90),
    lng: float = Form(..., ge=-180, le=180),
    accuracy_m: float = Form(..., ge=0, le=100_000),
    device_time: datetime = Form(...),
    device_id: str = Form(..., max_length=64),
    queued_offline: bool = Form(False),
    photo: UploadFile | None = File(None),
    user: models.User = require_role("official", "controller", "printer"),
    db: Session = Depends(get_db),
) -> ScanOut:
    # a plain def: FastAPI runs it in the thread pool, so the database work (and the
    # ledger lock) never blocks the event loop while another request holds it
    data = photo.file.read() if photo is not None else None
    try:
        scan, raised = service.record_scan(
            db,
            user=user,
            qr_payload=qr_payload,
            lat=lat,
            lng=lng,
            accuracy_m=accuracy_m,
            device_time=device_time,
            device_id=device_id,
            photo=data or None,
            queued_offline=queued_offline,
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    cp = db.get(models.RouteCheckpoint, scan.checkpoint_id) if scan.checkpoint_id else None
    return ScanOut(
        scan_id=str(scan.id),
        packet_id=scan.packet_id,
        sig_valid=scan.sig_valid,
        checkpoint_name=cp.name if cp else None,
        late_sync=scan.late_sync,
        device_time_trusted=scan.device_time_trusted,
        alerts_raised=[alert_schema(db, a) for a in raised],
    )


@router.get("/scans", response_model=list[ScanRow])
def scans(
    limit: int = 50, _: models.User = require_role(*HQ), db: Session = Depends(get_db)
) -> list[ScanRow]:
    return [
        ScanRow(**s.model_dump(), packet_id=pid)
        for pid, s in service.recent_scans(db, min(limit, 500))
    ]


@router.get("/scans/{scan_id}/photo", response_class=FileResponse)
def scan_photo(
    scan_id: uuid.UUID, _: models.User = require_role(*HQ), db: Session = Depends(get_db)
) -> FileResponse:
    scan = db.get(models.Scan, scan_id)
    if scan is None or not scan.photo_path or not Path(scan.photo_path).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No photo for this scan")
    ext = Path(scan.photo_path).suffix.lstrip(".")
    media = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[ext]
    # fixed image type, never served as HTML (PLAN.md section 11.2)
    return FileResponse(
        scan.photo_path, media_type=media, headers={"X-Content-Type-Options": "nosniff"}
    )


@router.get("/alerts", response_model=list[Alert])
def alerts(
    since: datetime | None = None,
    severity: str | None = None,
    packet_id: str | None = None,
    open_only: bool = False,
    _: models.User = require_role(*HQ),
    db: Session = Depends(get_db),
) -> list[Alert]:
    rows = service.list_alerts(db, since, severity, packet_id, open_only)
    return [alert_schema(db, a) for a in rows]


@router.post("/alerts/{alert_id}/ack", response_model=Alert)
def ack(
    alert_id: uuid.UUID,
    body: AckIn,
    user: models.User = require_role("official", "admin"),
    db: Session = Depends(get_db),
) -> Alert:
    try:
        a = service.acknowledge(db, alert_id, user, body.note)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return alert_schema(db, a)
