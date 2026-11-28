"""dna routes (PLAN section 4.6). Owner: P2.

STUB: router is registered in app/main.py so the file exists. Add the routes
below with their response models; keep paths and shapes exactly as in PLAN.md.

    POST /codebook/generate
    GET  /copies/{user_code}
    GET  /copies/{user_code}.pdf
    POST /booklets/generate/{paper_id}
    GET  /booklets/{booklet_id}
    POST /booklets/verify-qr
"""

from fastapi import APIRouter

router = APIRouter(tags=["dna"])
