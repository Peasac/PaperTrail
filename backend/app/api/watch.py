"""watch routes (PLAN section 4.8). Owner: P3.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    POST /watch/run
    GET  /watch/feed
    GET  /watch/status
    POST /tipline   (public, no auth)
"""

from fastapi import APIRouter

router = APIRouter(tags=["watch"])
