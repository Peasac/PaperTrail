"""Witness Ledger routes (PLAN 4.2). Owner: P1."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.schemas import Checkpoint, LedgerEvent, LegalHold, VerifyResult
from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.ledger import holds, service

router = APIRouter(tags=["ledger"])


class LedgerPage(BaseModel):
    events: list[LedgerEvent]
    next_seq: int | None = None


class TamperIn(BaseModel):
    seq: int
    field: Literal["payload", "actor_id", "at"]
    value: Any


class TamperOut(BaseModel):
    ok: bool
    seq: int
    note: str = "row edited directly; run verify"


@router.get("/ledger", response_model=LedgerPage)
def list_ledger(
    from_seq: int | None = None,
    to_seq: int | None = None,
    type: str | None = None,
    object_id: str | None = None,
    limit: int = 100,
    order: Literal["asc", "desc"] = "asc",
    _: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> LedgerPage:
    rows, next_seq = service.list_events(
        db, from_seq, to_seq, type, object_id, min(limit, 500), order
    )
    return LedgerPage(events=service.to_schema(rows, db), next_seq=next_seq)


@router.get("/ledger/verify", response_model=VerifyResult)
def verify(
    _: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> VerifyResult:
    return service.verify(db)


@router.post("/ledger/checkpoint", response_model=Checkpoint)
def checkpoint(
    user: models.User = require_role("admin"),
    db: Session = Depends(get_db),
) -> Checkpoint:
    cp = service.create_checkpoint(db, user.id)
    if cp is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "No new events since the last checkpoint")
    return service.checkpoint_schema(cp)


@router.get("/ledger/checkpoints", response_model=list[Checkpoint])
def checkpoints(
    _: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> list[Checkpoint]:
    return [service.checkpoint_schema(cp) for cp in service.list_checkpoints(db)]


@router.get("/ledger/holds", response_model=list[LegalHold])
def legal_holds(
    _: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> list[LegalHold]:
    return [
        LegalHold(
            id=str(h.id),
            object_type=h.object_type,  # type: ignore[arg-type]
            object_id=h.object_id,
            reason=h.reason,
            alert_id=str(h.alert_id) if h.alert_id else None,
            created_at=h.created_at,
        )
        for h in holds.list_holds(db)
    ]


@router.post("/demo/tamper", response_model=TamperOut)
def tamper(
    body: TamperIn,
    user: models.User = require_role("admin"),
    db: Session = Depends(get_db),
) -> TamperOut:
    if not settings.DEMO_MODE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tamper demo is disabled (DEMO_MODE=false)")
    try:
        service.tamper(db, user.id, body.seq, body.field, body.value)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return TamperOut(ok=True, seq=body.seq)
