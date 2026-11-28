"""Evidence Desk routes (PLAN section 4.9). Owner: P3."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.evidence import service

router = APIRouter(tags=["evidence"])


@router.get("/evidence/{leak_id}.pdf")
def evidence(
    leak_id: uuid.UUID,
    user: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf = service.pack(db, user, leak_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="evidence-{leak_id}.pdf"'},
    )
