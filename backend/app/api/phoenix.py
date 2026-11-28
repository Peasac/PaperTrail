"""Phoenix routes (PLAN section 4.5). Owner: P2."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.phoenix import schemas as ps
from app.phoenix import service

router = APIRouter(tags=["phoenix"])
DESK = ("investigator", "admin")


@router.post("/phoenix/quarantine", response_model=ps.QuarantineOut)
def quarantine(
    body: ps.QuarantineIn, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> ps.QuarantineOut:
    try:
        ids, fams = service.quarantine_with(
            db, user, body.question_ids, body.include_family, body.reason, body.leak_id
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return ps.QuarantineOut(quarantined=[str(i) for i in ids], families=fams)


@router.get("/phoenix/quarantine", response_model=list[ps.QuarantineRow])
def list_quarantine(
    user: models.User = require_role(*DESK, "official"), db: Session = Depends(get_db)
) -> list[ps.QuarantineRow]:
    return service.list_quarantine(db)


@router.post("/phoenix/rebuild/{paper_id}", response_model=ps.RebuildOut)
def rebuild(
    paper_id: uuid.UUID,
    body: ps.RebuildIn,
    user: models.User = require_role("admin"),
    db: Session = Depends(get_db),
) -> ps.RebuildOut:
    try:
        return service.rebuild(db, user, paper_id, body.advisor_inputs)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
