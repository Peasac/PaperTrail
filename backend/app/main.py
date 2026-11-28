"""FastAPI app factory, router registration and background scheduler. Owner: P1."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    attribution,
    compiler,
    dna,
    evidence,
    exposure,
    handoff,
    ledger,
    phoenix,
    platform,
    privacy,
    radar,
    redteam,
    seals,
    watch,
)
from app.core.config import settings
from app.db.session import session_scope

log = logging.getLogger("papertrail")

ROUTERS = [
    platform.router,
    ledger.router,
    seals.router,
    exposure.router,
    compiler.router,
    phoenix.router,
    dna.router,
    radar.router,
    attribution.router,
    watch.router,
    redteam.router,
    evidence.router,
    privacy.router,
    handoff.router,
]


# --------------------------------------------------------------------------- jobs


def checkpoint_job() -> None:
    from app.ledger.service import create_checkpoint, resend_pending

    with session_scope() as db:
        resend_pending(db)
        create_checkpoint(db)


def alert_job() -> None:
    from app.seals.alerts import evaluate

    with session_scope() as db:
        evaluate(db)


def watch_job() -> None:
    """LeakWatch: our test channel and the simulated feed (P3)."""
    from app.watch.service import run

    try:
        with session_scope() as db:
            run(db, None)
    except Exception:  # pragma: no cover - logged, never kills the scheduler
        log.exception("watch job failed")


def register_jobs(scheduler: AsyncIOScheduler) -> None:
    """Every background job is registered here.

    - ledger checkpoint: every CHECKPOINT_MINUTES (P1)
    - SealChain alert engine: every 30 s safety net (P1)
    - LeakWatch scan: every settings.watch_interval_minutes (P3)
    """
    scheduler.add_job(
        checkpoint_job,
        "interval",
        minutes=settings.CHECKPOINT_MINUTES,
        id="ledger.checkpoint",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        watch_job,
        "interval",
        minutes=settings.watch_interval_minutes,
        id="watch.run",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        alert_job,
        "interval",
        seconds=30,
        id="seals.alerts",
        max_instances=1,
        coalesce=True,
    )


# --------------------------------------------------------------------------- app


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    from app.platform.service import load_clock

    try:
        with session_scope() as db:
            load_clock(db)
    except Exception as exc:  # DB may not be migrated yet on first boot
        log.warning("could not restore demo clock: %s", exc)

    scheduler: AsyncIOScheduler | None = None
    if settings.RUN_SCHEDULER:
        scheduler = AsyncIOScheduler(timezone="UTC")
        register_jobs(scheduler)
        scheduler.start()
    try:
        yield
    finally:
        if scheduler:
            scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    app = FastAPI(
        title="PaperTrail API",
        version="0.1.0",
        description="Every paper leaves a trail. All data is synthetic.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for r in ROUTERS:
        app.include_router(r, prefix="/api")
    return app


app = create_app()
