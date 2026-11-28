"""Name reveal routes (guide module 8, privacy). Owner: P1."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.privacy import schemas as ps
from app.privacy import service

router = APIRouter(tags=["privacy"])


def _err(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    return HTTPException(409, {"rule": "name_reveal", "message": str(exc)})


@router.post("/reveals", response_model=ps.Reveal, status_code=201)
def request_reveal(
    body: ps.RevealIn,
    user: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> ps.Reveal:
    try:
        return service.schema(
            db, service.request(db, user, body.user_code, body.reason, body.leak_id)
        )
    except (LookupError, service.RevealError) as exc:
        raise _err(exc) from exc


@router.get("/reveals", response_model=list[ps.Reveal])
def list_reveals(
    user: models.User = require_role("investigator", "admin", "official"),
    db: Session = Depends(get_db),
) -> list[ps.Reveal]:
    return [service.schema(db, r) for r in service.list_reveals(db)]


@router.post("/reveals/{reveal_id}/decide", response_model=ps.Reveal)
def decide(
    reveal_id: uuid.UUID,
    body: ps.DecideIn,
    user: models.User = require_role("official"),
    db: Session = Depends(get_db),
) -> ps.Reveal:
    try:
        return service.schema(db, service.decide(db, user, reveal_id, body.decision, body.note))
    except (LookupError, service.RevealError) as exc:
        raise _err(exc) from exc


@router.get("/reveals/{reveal_id}/identity", response_model=ps.IdentityOut)
def identity(
    reveal_id: uuid.UUID,
    user: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> ps.IdentityOut:
    try:
        return service.identity(db, user, reveal_id)
    except (LookupError, service.RevealError) as exc:
        raise _err(exc) from exc
