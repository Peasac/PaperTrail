"""LeakRadar routes (PLAN section 4.7). Owner: P3."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import require_role
from app.db import models
from app.db.session import get_db, session_scope
from app.radar import service
from app.radar.schemas import Leak, LeakSummary

router = APIRouter(tags=["radar"])
DESK = ("investigator", "admin")
MAX_UPLOAD = 20 * 1024 * 1024


def process_in_background(leak_id: uuid.UUID) -> None:
    with session_scope() as db:
        service.process_leak(db, leak_id)


@router.post("/leaks", status_code=202)
async def upload_leak(
    background: BackgroundTasks,
    file: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    source: str = Form(default="upload"),
    source_ref: str | None = Form(default=None),
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> JSONResponse:
    if (file is None) == (not text):
        raise HTTPException(400, "Send either a file or text")
    data: bytes | str
    if file is not None:
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "File too large")
    else:
        data = text or ""
    try:
        lid = service.ingest(db, "upload", data, source_ref)
    except ValueError as exc:
        raise HTTPException(415, str(exc)) from exc
    leak = db.get(models.LeakItem, lid)
    assert leak is not None
    # the background worker uses its own session: the leak row must be committed first
    db.commit()
    background.add_task(process_in_background, lid)
    return JSONResponse(
        status_code=202,
        content={
            "leak_id": str(lid),
            "sha256": leak.sha256,
            "duplicate_of": str(leak.duplicate_of) if leak.duplicate_of else None,
            "status": "processing",
        },
    )


@router.get("/leaks", response_model=list[LeakSummary])
def list_leaks(
    limit: int = 50,
    include_redteam: bool = False,
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> list[LeakSummary]:
    return [
        service.summary_schema(db, x)
        for x in service.list_leaks(db, min(limit, 200), include_redteam=include_redteam)
    ]


@router.get("/leaks/{leak_id}", response_model=Leak)
def get_leak(
    leak_id: uuid.UUID, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> Leak:
    leak = db.get(models.LeakItem, leak_id)
    if leak is None:
        raise HTTPException(404, "No such leak")
    return service.leak_schema(db, leak)


@router.get("/leaks/{leak_id}/file")
def leak_file(
    leak_id: uuid.UUID, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> FileResponse:
    leak = db.get(models.LeakItem, leak_id)
    if leak is None or not leak.file_path:
        raise HTTPException(404, "No file for this leak")
    path = (settings.STORAGE_DIR / leak.file_path).resolve()
    if settings.STORAGE_DIR.resolve() not in path.parents:
        raise HTTPException(404, "No file")
    return FileResponse(path)
