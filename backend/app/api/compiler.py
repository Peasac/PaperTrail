"""Risk Compiler routes (PLAN section 4.5). Owner: P2."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.compiler import schemas as cs
from app.compiler import service
from app.core.schemas import Paper
from app.core.security import require_role
from app.db import models
from app.db.session import get_db

router = APIRouter(tags=["compiler"])


@router.post("/papers/compile", response_model=cs.CompileOut)
def compile_paper(
    body: cs.CompileIn, user: models.User = require_role("admin"), db: Session = Depends(get_db)
) -> cs.CompileOut:
    try:
        p, result, baselines = service.compile_paper(db, user, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except service.NoFairPaper as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"rule": "no_fair_paper", "message": str(exc)}
        ) from exc
    return cs.CompileOut(
        paper=service.paper_schema(db, p),
        per_user=service.per_user(db, p),
        baselines={k: cs.Baseline(**v) for k, v in baselines.items()},
        solve_ms=result.solve_ms,
        solver_status=result.status,
        cap_pct=body.cap_pct,
    )


@router.get("/papers", response_model=list[Paper])
def list_papers(
    exam_id: uuid.UUID | None = None,
    user: models.User = require_role("official", "admin", "investigator"),
    db: Session = Depends(get_db),
) -> list[Paper]:
    return [service.paper_schema(db, p) for p in service.list_papers(db, exam_id)]


@router.get("/papers/{paper_id}", response_model=cs.PaperDetail)
def get_paper(
    paper_id: uuid.UUID,
    user: models.User = require_role("official", "admin", "investigator"),
    db: Session = Depends(get_db),
) -> cs.PaperDetail:
    p = db.get(models.Paper, paper_id)
    if p is None:
        raise HTTPException(404, "No such paper")
    return service.detail(db, p)


@router.post("/papers/{paper_id}/approve", response_model=cs.ApproveOut)
def approve(
    paper_id: uuid.UUID,
    body: cs.ApproveIn,
    user: models.User = require_role("official"),
    db: Session = Depends(get_db),
) -> cs.ApproveOut:
    try:
        p = service.approve(db, user, paper_id, body.decision, body.note)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except service.ApprovalError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"rule": "approval", "message": str(exc)}
        ) from exc
    return cs.ApproveOut(paper=service.paper_schema(db, p), approvals=service.approvals(db, p))
