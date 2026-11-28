"""ExposureGuard routes (PLAN section 4.4). Owner: P2."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.security import INSIDER_ROLES, require_role
from app.db import models
from app.db.session import get_db
from app.exposure import schemas as xs
from app.exposure import service
from app.seals.alerts import alert_schema

router = APIRouter(tags=["exposure"])
DESK = ("investigator", "admin")


def _bad(exc: Exception) -> HTTPException:
    code = (
        status.HTTP_404_NOT_FOUND if isinstance(exc, LookupError) else status.HTTP_400_BAD_REQUEST
    )
    return HTTPException(code, str(exc))


@router.post(
    "/assignments",
    response_model=xs.AssignmentOut,
    status_code=201,
    responses={409: {"description": "Blocked by exposure_cap, role_separation or window_overlap"}},
)
def create_assignment(
    body: xs.AssignmentIn, user: models.User = require_role("admin"), db: Session = Depends(get_db)
):  # type: ignore[no-untyped-def]
    try:
        res = service.create_assignment(
            db,
            user,
            body.user_code,
            body.stage,
            body.subject,
            body.block_id,
            body.window_start,
            body.window_end,
        )
    except (LookupError, ValueError) as exc:
        raise _bad(exc) from exc
    if isinstance(res, service.Blocked):
        # returned (not raised) so the refusal and its ledger event are committed
        return JSONResponse(
            status_code=409,
            content={
                "detail": {
                    "rule": res.rule,
                    "message": res.message,
                    "projected_exposure_pct": res.projected_exposure_pct,
                    "assignment_id": str(res.assignment.id),
                }
            },
        )
    row, pct = res
    return xs.AssignmentOut(
        assignment=service.assignment_schema(row, service.users_by_id(db)),
        projected_exposure_pct=pct,
    )


@router.get("/assignments", response_model=list[xs.Assignment])
def list_assignments(
    user_code: str | None = None,
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> list[xs.Assignment]:
    return service.list_assignments(db, user_code)


@router.get("/assignments/projection", response_model=xs.ProjectionOut)
def projection(
    user_code: str,
    block_id: str | None = None,
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> xs.ProjectionOut:
    target = db.scalar(select(models.User).where(models.User.code == user_code))
    if target is None:
        raise HTTPException(404, "No such user")
    return xs.ProjectionOut(
        user_code=user_code,
        block_id=block_id,
        current_pct=service.projected_pct(db, target, None),
        projected_pct=service.projected_pct(db, target, block_id),
        cap_pct=settings.EXPOSURE_CAP_PCT,
    )


@router.get("/exposure/projections", response_model=list[xs.InsiderProjection])
def projections(
    user: models.User = require_role("investigator", "admin", "official"),
    db: Session = Depends(get_db),
) -> list[xs.InsiderProjection]:
    return service.projections(db)


@router.get("/blocks", response_model=list[xs.BlockInfo])
def blocks(
    user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> list[xs.BlockInfo]:
    return service.blocks_overview(db)


@router.post("/sessions/start", response_model=xs.SessionOut)
def start_session(
    body: xs.SessionIn,
    user: models.User = require_role(*INSIDER_ROLES),
    db: Session = Depends(get_db),
) -> xs.SessionOut:
    try:
        s = service.start_session(db, user, body.device_label, body.room_id)
    except LookupError as exc:
        raise _bad(exc) from exc
    return xs.SessionOut(session_id=str(s.id), token=s.token)


@router.post("/access", response_model=xs.AccessOut)
def access(
    body: xs.AccessIn,
    user: models.User = require_role(*INSIDER_ROLES),
    db: Session = Depends(get_db),
) -> xs.AccessOut:
    try:
        ev = service.record_access(
            db, user, body.session_id, body.question_id, body.action, body.dwell_ms
        )
    except LookupError as exc:
        raise _bad(exc) from exc
    return xs.AccessOut(allowed=ev.allowed, event_id=str(ev.id), reason=ev.reason)


@router.get("/workspace", response_model=xs.Workspace)
def workspace(
    session_id: uuid.UUID,
    user: models.User = require_role(*INSIDER_ROLES),
    db: Session = Depends(get_db),
) -> xs.Workspace:
    from app.dna.copies import copy_items, overlay_text

    sess = db.get(models.AccessSession, session_id)
    if sess is None or sess.user_id != user.id:
        raise HTTPException(404, "No such session")
    users = service.users_by_id(db)
    rows = list(
        db.scalars(
            select(models.Assignment)
            .where(models.Assignment.user_id == user.id, models.Assignment.status != "blocked")
            .order_by(models.Assignment.block_id)
        )
    )
    now = clock.to_utc(clock.now())
    open_rows = [
        a for a in rows if clock.to_utc(a.window_start) <= now <= clock.to_utc(a.window_end)
    ]
    allowed = service.allowed_questions(db, user)
    items = copy_items(db, user, only=allowed) if open_rows else []
    hindi: dict[str, dict[str, Any]] = {}
    if items and user.role == "translator":
        english = {i["question_id"]: i["text"] for i in items}
        hindi = {
            i["question_id"]: i
            for i in copy_items(db, user, only=allowed, lang="hi")
            if i["text"] != english.get(i["question_id"])
        }
    if open_rows:
        end = max(clock.to_utc(a.window_end) for a in open_rows)
        until = (end + timedelta(hours=5, minutes=30)).strftime("%d %b %H:%M")
        label = f"Window open until {until} IST"
    elif rows:
        label = "Your time window has closed. Items stay locked."
    else:
        label = "No blocks assigned."
    return xs.Workspace(
        user_code=user.code,
        role=user.role,
        stage=rows[0].stage if rows else None,
        session_id=str(sess.id),
        session_ref=sess.token[:8],
        overlay_text=overlay_text(user, sess),
        window_open=bool(open_rows),
        window_label=label,
        assignments=[service.assignment_schema(a, users) for a in rows],
        questions=[
            xs.WorkspaceQuestion(
                question_id=i["question_id"],
                code=f"Item {i['number']}",
                block_id=i["block_id"],
                topic=i["topic"],
                text=i["text"],
                options=i["options"],
                text_hi=hindi.get(i["question_id"], {}).get("text"),
                options_hi=hindi.get(i["question_id"], {}).get("options"),
            )
            for i in items
        ],
        rough_sheets=service.rough_status(db, user.code),
    )


@router.get("/exposure/matrix", response_model=xs.MatrixOut)
def matrix(
    paper_id: uuid.UUID | None = None,
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> xs.MatrixOut:
    try:
        return xs.MatrixOut(**service.matrix(db, paper_id))
    except LookupError as exc:
        raise _bad(exc) from exc


@router.get("/exposure/graph", response_model=xs.GraphOut)
def graph(
    user_code: str | None = None,
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> xs.GraphOut:
    return xs.GraphOut(**service.graph(db, user_code))  # type: ignore[arg-type]


@router.post("/rough-sheets/issue", response_model=xs.RoughIssueOut)
def rough_issue(
    body: xs.RoughIssueIn,
    user: models.User = require_role("admin", "official"),
    db: Session = Depends(get_db),
) -> xs.RoughIssueOut:
    try:
        return xs.RoughIssueOut(serials=service.issue_rough(db, user, body.user_code, body.count))
    except (LookupError, ValueError) as exc:
        raise _bad(exc) from exc


@router.post("/rough-sheets/return")
def rough_return(
    body: xs.RoughReturnIn,
    user: models.User = require_role("admin", "official"),
    db: Session = Depends(get_db),
) -> dict:  # type: ignore[type-arg]
    try:
        returned, missing, alert = service.return_rough(db, user, body.user_code, body.serials)
    except LookupError as exc:
        raise _bad(exc) from exc
    out: dict = {"returned": returned, "missing": missing}  # type: ignore[type-arg]
    if alert is not None:
        out["alert"] = alert_schema(db, alert).model_dump(mode="json")
    return out


@router.get("/rough-sheets", response_model=list[xs.RoughSheet])
def rough_list(
    user_code: str | None = None,
    user: models.User = require_role("admin", "official", "investigator"),
    db: Session = Depends(get_db),
) -> list[xs.RoughSheet]:
    return service.rough_status(db, user_code)


@router.get("/behaviour/scores", response_model=list[xs.BehaviourScore])
def behaviour(
    user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> list[xs.BehaviourScore]:
    return service.behaviour(db)
