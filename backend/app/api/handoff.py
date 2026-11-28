"""Handoff receipt routes: setter -> translator -> approver."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.handoff import schemas as hs
from app.handoff import service

router = APIRouter(tags=["handoff"])


def _conflict(exc: Exception) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, {"rule": "handoff", "message": str(exc)})


@router.get("/handoffs", response_model=hs.HandoffsOut)
def list_handoffs(
    user: models.User = require_role("setter", "translator", "official", "investigator", "admin"),
    db: Session = Depends(get_db),
) -> hs.HandoffsOut:
    return service.listing(db, user)


@router.post("/handoffs/send", response_model=hs.HandoffRow)
def send(
    body: hs.SendIn,
    user: models.User = require_role("setter", "translator"),
    db: Session = Depends(get_db),
) -> hs.HandoffRow:
    try:
        h = service.send(db, user, body.block_id, body.to_code)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except service.HandoffError as exc:
        raise _conflict(exc) from exc
    return service.row(h, {u.id: u for u in db.query(models.User)})


@router.post("/handoffs/{handoff_id}/receive", response_model=hs.ReceiveOut)
def receive(
    handoff_id: uuid.UUID,
    user: models.User = require_role("translator", "official"),
    db: Session = Depends(get_db),
) -> hs.ReceiveOut:
    try:
        h, ok = service.receive(db, user, handoff_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except service.HandoffError as exc:
        raise _conflict(exc) from exc
    msg = (
        f"{h.block_id} received: {h.items} questions, hashes match."
        if ok
        else f"{h.block_id} changed after it was sent. Returned to the sender to send again."
    )
    return hs.ReceiveOut(
        handoff=service.row(h, {u.id: u for u in db.query(models.User)}), ok=ok, message=msg
    )
