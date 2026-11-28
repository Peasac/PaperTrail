"""LeakWatch routes (PLAN section 4.8). Owner: P3."""

from __future__ import annotations

from datetime import datetime

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.radar import process_in_background
from app.core.config import settings
from app.core.ratelimit import SlidingWindowLimiter
from app.core.schemas import UtcDatetime
from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.radar import service as radar
from app.radar.preprocess import kind_of
from app.radar.schemas import LeakSummary
from app.watch import service

router = APIRouter(tags=["watch"])
tip_limiter = SlidingWindowLimiter(settings.TIPLINE_RATE_PER_HOUR, 3600)


class RunIn(BaseModel):
    sources: list[str] | None = None


class RunError(BaseModel):
    source: str
    message: str


class RunOut(BaseModel):
    fetched: int
    new_items: int
    leak_ids: list[str]
    errors: list[RunError]


class SourceStatus(BaseModel):
    name: str
    ok: bool
    cursor: str | None = None
    last_error: str | None = None


class WatchStatusOut(BaseModel):
    interval_minutes: int
    exam_day_mode: bool
    last_run_at: UtcDatetime | None = None
    sources: list[SourceStatus]


class TipOut(BaseModel):
    receipt_id: str
    message: str


@router.post("/watch/run", response_model=RunOut)
def run(
    body: RunIn, user: models.User = require_role("admin"), db: Session = Depends(get_db)
) -> RunOut:
    bad = set(body.sources or []) - set(service.SOURCES)
    if bad:
        raise HTTPException(400, f"Unknown sources: {', '.join(sorted(bad))}")
    return RunOut(**service.run(db, user.id, body.sources))


@router.get("/watch/feed", response_model=list[LeakSummary])
def feed(
    since: datetime | None = None,
    user: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> list[LeakSummary]:
    return [radar.summary_schema(db, x) for x in radar.list_leaks(db, 100, since=since)]


@router.get("/watch/status", response_model=WatchStatusOut)
def status(
    user: models.User = require_role("admin", "investigator"), db: Session = Depends(get_db)
) -> WatchStatusOut:
    return WatchStatusOut(**service.status(db))


@router.post("/tipline", response_model=TipOut)
async def tipline(
    request: Request,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    note: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> TipOut:
    """Public: no login. Content-checked file type, size cap and a per-IP hourly limit."""
    ip = request.client.host if request.client else "unknown"
    if not tip_limiter.allow(ip):
        raise HTTPException(429, "Too many tips from this address; try again later")
    if note and len(note) > 1000:
        raise HTTPException(400, "Note is longer than 1,000 characters")
    cap = settings.TIPLINE_MAX_MB * 1024 * 1024
    data = await file.read(cap + 1)
    if len(data) > cap:
        raise HTTPException(413, f"File is larger than {settings.TIPLINE_MAX_MB} MB")
    if kind_of(data) not in ("jpeg", "png", "pdf"):
        raise HTTPException(415, "Only JPEG, PNG or PDF files are accepted")
    receipt, lid = service.tip(db, data, note)
    # the background worker uses its own session: the leak row must be committed first
    db.commit()
    background.add_task(process_in_background, lid)
    return TipOut(receipt_id=receipt, message="Thank you. Your tip was received.")
