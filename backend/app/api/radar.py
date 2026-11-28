"""radar routes (PLAN section 4.7). Owner: P3.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    POST /leaks
    GET  /leaks
    GET  /leaks/{id}
"""

from fastapi import APIRouter

router = APIRouter(tags=["radar"])
