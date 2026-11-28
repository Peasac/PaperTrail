"""SealChain routes (PLAN section 4.3). Owner: P1."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.schemas import Alert
from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.seals import generator, packing, service, tracking
from app.seals.alerts import alert_schema
from app.seals.schemas import (
    TRIP_STATE_LABELS,
    AckIn,
    EnvelopeRow,
    GeneratedPacket,
    GenerateIn,
    GenerateOut,
    PackDemoIn,
    PacketDetail,
    PackIn,
    PackOut,
    PackScanRow,
    PingsIn,
    PingsOut,
    ScanOut,
    ScanRow,
    StationOut,
    StatusOut,
    TripOut,
    TripPoint,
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


# --------------------------------------------------------------------------- press packing

PRESS = ("printer", "admin")


def _scan_row(r: models.PackScan) -> PackScanRow:
    return PackScanRow(
        id=str(r.id),
        booklet_id=r.booklet_id,
        result=r.result,
        result_label=packing.RESULT_LABELS.get(r.result, r.result),
        ok=r.result == "packed",
        at=r.at,
    )


def _packing_errors(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    return HTTPException(status.HTTP_409_CONFLICT, {"rule": "packing", "message": str(exc)})


@router.get("/press/envelopes", response_model=list[EnvelopeRow])
def press_envelopes(
    user: models.User = require_role(*PRESS, "investigator"), db: Session = Depends(get_db)
) -> list[EnvelopeRow]:
    return [EnvelopeRow(**r) for r in packing.envelopes(db)]


@router.get("/press/envelopes/{envelope_id}", response_model=StationOut)
def press_station(
    envelope_id: str,
    user: models.User = require_role(*PRESS, "investigator"),
    db: Session = Depends(get_db),
) -> StationOut:
    try:
        st = packing.station(db, envelope_id)
    except LookupError as exc:
        raise _packing_errors(exc) from exc
    return StationOut(**{**st, "recent": [_scan_row(r) for r in st["recent"]]})


def _pack(db: Session, user: models.User, envelope_id: str, payload: str) -> PackOut:
    try:
        row, msg = packing.pack(db, user, envelope_id, payload)
    except (LookupError, packing.PackingError) as exc:
        raise _packing_errors(exc) from exc
    st = packing.station(db, envelope_id)
    return PackOut(scan=_scan_row(row), message=msg, packed=st["packed"], planned=st["planned"])


@router.post("/press/envelopes/{envelope_id}/pack", response_model=PackOut)
def press_pack(
    envelope_id: str,
    body: PackIn,
    user: models.User = require_role(*PRESS),
    db: Session = Depends(get_db),
) -> PackOut:
    return _pack(db, user, envelope_id, body.qr_payload)


@router.post("/press/envelopes/{envelope_id}/demo-scan", response_model=PackOut)
def press_demo_scan(
    envelope_id: str,
    body: PackDemoIn,
    user: models.User = require_role(*PRESS),
    db: Session = Depends(get_db),
) -> PackOut:
    """Demo buttons: scan the next booklet, one from another envelope, one already
    packed, or a forged QR. DEMO_MODE only."""
    if not settings.DEMO_MODE:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demo scans are off")
    if body.kind == "rest":  # scan every remaining booklet, one real scan each
        out: PackOut | None = None
        try:
            while True:
                payload = packing.demo_payload(db, envelope_id, "next")
                out = _pack(db, user, envelope_id, payload)
        except packing.PackingError:
            pass
        except LookupError as exc:
            raise _packing_errors(exc) from exc
        if out is None:
            raise _packing_errors(packing.PackingError("Every planned booklet is already packed."))
        out.message = f"All {out.planned} booklets scanned in. {envelope_id} is ready to seal."
        return out
    try:
        payload = packing.demo_payload(db, envelope_id, body.kind)
    except (LookupError, packing.PackingError) as exc:
        raise _packing_errors(exc) from exc
    return _pack(db, user, envelope_id, payload)


@router.post("/press/envelopes/{envelope_id}/seal", response_model=StationOut)
def press_seal(
    envelope_id: str, user: models.User = require_role(*PRESS), db: Session = Depends(get_db)
) -> StationOut:
    try:
        packing.seal(db, user, envelope_id)
    except (LookupError, packing.PackingError) as exc:
        raise _packing_errors(exc) from exc
    st = packing.station(db, envelope_id)
    return StationOut(**{**st, "recent": [_scan_row(r) for r in st["recent"]]})


@router.post("/press/reserve", response_model=StationOut, status_code=201)
def press_reserve(
    user: models.User = require_role(*PRESS), db: Session = Depends(get_db)
) -> StationOut:
    """Print a reserve envelope (30 booklets for the story centre) to pack at the press."""
    try:
        e = packing.print_reserve(db, user)
    except packing.PackingError as exc:
        raise _packing_errors(exc) from exc
    st = packing.station(db, e.id)
    return StationOut(**{**st, "recent": []})


# --------------------------------------------------------------------------- driver tracking


def _site_code(db: Session, site_id: uuid.UUID | None) -> str:
    site = db.get(models.Site, site_id) if site_id else None
    return site.code if site else "?"


def _trip_out(db: Session, t: models.Trip) -> TripOut:
    s = tracking.state(db, t)
    a, b = tracking.ends(db, t)
    driver = db.get(models.User, t.driver_id)
    ps = s["pings"]
    step = max(1, len(ps) // 150)
    trail = [[p.lat, p.lng] for p in ps[::step]]
    if ps and trail[-1] != [ps[-1].lat, ps[-1].lng]:
        trail.append([ps[-1].lat, ps[-1].lng])
    return TripOut(
        id=str(t.id),
        packet_id=t.packet_id,
        driver_code=driver.code if driver else "?",
        from_name=a.name,
        to_name=b.name,
        to_site=_site_code(db, b.site_id),
        from_lat=a.lat,
        from_lng=a.lng,
        to_lat=b.lat,
        to_lng=b.lng,
        started_at=t.started_at,
        ended_at=t.ended_at,
        status=t.status,  # type: ignore[arg-type]
        state=s["state"],
        state_label=TRIP_STATE_LABELS[s["state"]],
        points=len(ps),
        last=TripPoint(lat=ps[-1].lat, lng=ps[-1].lng, at=ps[-1].at) if ps else None,
        silent_min=round(s["silent_min"], 1) if s["silent_min"] is not None else None,
        trail=trail,
    )


@router.get("/trips", response_model=list[TripOut])
def list_trips(
    active_only: bool = False,
    user: models.User = require_role(*HQ, "controller"),
    db: Session = Depends(get_db),
) -> list[TripOut]:
    """Driver trips with their trails. Drivers see only their own."""
    q = select(models.Trip).order_by(models.Trip.started_at.desc())
    if active_only:
        q = q.where(models.Trip.status == "active")
    if user.role == "controller":
        q = q.where(models.Trip.driver_id == user.id)
    return [_trip_out(db, t) for t in db.scalars(q.limit(60))]


@router.post("/trips/pings", response_model=PingsOut)
def post_pings(
    body: PingsIn, user: models.User = require_role("controller"), db: Session = Depends(get_db)
) -> PingsOut:
    """Positions from the driver's phone (trip mode). They go to every open trip the
    driver is on; the alert engine runs for those packets at once."""
    from app.seals.alerts import evaluate

    trips = tracking.add_pings(
        db,
        user,
        [tracking.Fix(lat=f.lat, lng=f.lng, accuracy_m=f.accuracy_m, at=f.at) for f in body.fixes],
        body.packet_ids,
    )
    raised = evaluate(db, [t.packet_id for t in trips]) if trips else []
    return PingsOut(
        trips=[t.packet_id for t in trips], alerts_raised=[alert_schema(db, a) for a in raised]
    )
