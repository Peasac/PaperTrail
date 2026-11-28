"""phoenix routes (PLAN section 4.5). Owner: P2.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    POST /phoenix/quarantine
    GET  /phoenix/quarantine
    POST /phoenix/rebuild/{paper_id}
"""

from fastapi import APIRouter

router = APIRouter(tags=["phoenix"])
