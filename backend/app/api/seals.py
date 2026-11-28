"""seals routes (PLAN section 4.3). Owner: P1.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    POST /packets/generate
    GET  /packets/labels.pdf
    GET  /packets/status
    GET  /packets/{packet_id}
    POST /scans
    GET  /alerts
    POST /alerts/{id}/ack
"""

from fastapi import APIRouter

router = APIRouter(tags=["seals"])
