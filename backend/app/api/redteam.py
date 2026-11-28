"""redteam routes (PLAN section 4.9). Owner: P3.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    GET  /redteam/attacks
    POST /redteam/attack
    POST /redteam/montecarlo
    POST /redteam/calibrate
"""

from fastapi import APIRouter

router = APIRouter(tags=["redteam"])
