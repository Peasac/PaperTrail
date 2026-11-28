"""Red Team Lab routes (PLAN section 4.9). Owner: P3."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.redteam import service
from app.redteam.registry import ATTACKS, MONTECARLO_DEFAULT

router = APIRouter(tags=["redteam"])
DESK = ("investigator", "admin")


class AttackInfoOut(BaseModel):
    name: str
    label: str
    description: str
    targets: list[str]
    slow: bool


class Target(BaseModel):
    kind: Literal["insider_copy", "booklet"]
    user_code: str | None = None
    booklet_id: int | None = None


class AttackIn(BaseModel):
    attack: str
    target: Target
    seed: int = 1


class Layers(BaseModel):
    variants: bool
    option_order: bool
    decoy: bool
    qr: bool
    trustmark: bool
    order_set: bool


class Top(BaseModel):
    user_code: str
    log10_lr: float
    status: str


class AttackOut(BaseModel):
    artifact_url: str | None
    preview_text: str | None = None
    leak_id: str | None
    layers_survived: Layers
    attribution_held: bool
    top: Top | None = None
    matched: int
    verdict: str | None = None
    note: str
    planted: list[str]


class MonteCarloIn(BaseModel):
    attack: str
    n: int = Field(default=200, ge=5, le=1000)
    seed: int = 1


class Distributions(BaseModel):
    planted_source: list[float]
    others: list[float]


class MonteCarloOut(BaseModel):
    attack: str
    n: int
    top1_accuracy: float
    false_lead_rate: float
    inconclusive_rate: float
    tau_log10: float
    distributions: Distributions
    seconds: float


class CalibrateIn(BaseModel):
    n: int = Field(default=1000, ge=20, le=5000)
    target_false_lead_rate: float = Field(default=0.001, gt=0, lt=0.5)
    seed: int = 1


class CalibrateOut(BaseModel):
    tau_log10: float
    achieved_false_lead_rate: float
    planted_above_tau: float
    innocent_samples: int
    n: int


class RunRow(BaseModel):
    kind: str
    params: dict[str, Any]
    result: dict[str, Any]
    created_at: str


@router.get("/redteam/attacks", response_model=list[AttackInfoOut])
def attacks(user: models.User = require_role(*DESK)) -> list[AttackInfoOut]:
    return [
        AttackInfoOut(
            name=a.name, label=a.label, description=a.description, targets=a.targets, slow=a.image
        )
        for a in ATTACKS.values()
    ]


@router.post("/redteam/attack", response_model=AttackOut)
def attack(
    body: AttackIn, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> Any:
    t = body.target.model_dump()
    if body.target.kind == "insider_copy" and not body.target.user_code:
        raise HTTPException(400, "user_code is required")
    if body.target.kind == "booklet" and body.target.booklet_id is None:
        raise HTTPException(400, "booklet_id is required")
    try:
        return service.run_attack(db, user, body.attack, t, body.seed)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except (ValueError, LookupError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/redteam/montecarlo", response_model=MonteCarloOut)
def montecarlo(
    body: MonteCarloIn, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> Any:
    try:
        return service.montecarlo(db, user, body.attack, body.n, body.seed)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/redteam/calibrate", response_model=CalibrateOut)
def calibrate(
    body: CalibrateIn, user: models.User = require_role("admin"), db: Session = Depends(get_db)
) -> Any:
    return service.calibrate(db, user, body.n, body.target_false_lead_rate, body.seed)


@router.get("/redteam/runs", response_model=list[RunRow])
def runs(user: models.User = require_role(*DESK), db: Session = Depends(get_db)) -> list[RunRow]:
    from app.core import clock

    return [
        RunRow(kind=r.kind, params=r.params, result=r.result, created_at=clock.iso(r.created_at))
        for r in service.recent_runs(db)
    ]


@router.get("/redteam/defaults")
def defaults(user: models.User = require_role(*DESK)) -> dict[str, Any]:
    return {"montecarlo": MONTECARLO_DEFAULT, "image_runs_max": service.IMAGE_MC_MAX}


@router.get("/redteam/artifacts/{name}")
def artifact(name: str, user: models.User = require_role(*DESK)) -> FileResponse:
    base = (settings.STORAGE_DIR / service.ARTIFACT_DIR).resolve()
    path = (base / name).resolve()
    if base not in path.parents or not path.exists():
        raise HTTPException(404, "No such artifact")
    return FileResponse(path)
