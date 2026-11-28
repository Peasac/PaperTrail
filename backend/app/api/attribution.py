"""Attribution routes (PLAN section 4.7). Owner: P3."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.attribution import service
from app.attribution.schemas import Attribution
from app.core.security import require_role
from app.db import models
from app.db.session import get_db

router = APIRouter(tags=["attribution"])


@router.get("/leaks/{leak_id}/attribution", response_model=Attribution)
def get_attribution(
    leak_id: uuid.UUID,
    user: models.User = require_role("investigator", "admin"),
    db: Session = Depends(get_db),
) -> Attribution:
    leak = db.get(models.LeakItem, leak_id)
    if leak is None:
        raise HTTPException(404, "No such leak")
    if leak.status == "processing":
        raise HTTPException(
            409, {"rule": "processing", "message": "Still processing; try again shortly"}
        )
    return service.stored(db, leak_id) or service.attribute(db, leak_id)
