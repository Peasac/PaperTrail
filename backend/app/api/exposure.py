"""exposure routes (PLAN section 4.4). Owner: P2.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    POST /assignments
    GET  /assignments
    POST /sessions/start
    POST /access
    GET  /exposure/matrix
    GET  /exposure/graph
    POST /rough-sheets/issue
    POST /rough-sheets/return
    GET  /behaviour/scores
"""

from fastapi import APIRouter

router = APIRouter(tags=["exposure"])
