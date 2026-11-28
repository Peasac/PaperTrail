"""PaperDNA routes (PLAN section 4.6). Owner: P2."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.schemas import Booklet
from app.core.security import require_role
from app.db import models
from app.db.session import get_db
from app.dna import booklets, codebook, copies

router = APIRouter(tags=["dna"])
DESK = ("investigator", "admin")


class CodebookIn(BaseModel):
    seed: int = 42
    min_hamming: int = Field(default=8, ge=1, le=100)
    decoys_per_user: int = Field(default=2, ge=0, le=5)


class CodebookOut(BaseModel):
    users: int
    positions: int
    min_distance_achieved: int
    decoys_assigned: int


class CopyQuestion(BaseModel):
    question_id: str
    number: int
    text: str
    options: list[str]


class CopyOut(BaseModel):
    user_code: str
    session_token: str
    overlay_text: str
    questions: list[CopyQuestion]


class ComparePair(BaseModel):
    question_id: str
    code: str
    a_text: str
    b_text: str
    a_options: list[str]
    b_options: list[str]
    same_version: bool
    same_order: bool


class CompareOut(BaseModel):
    a: str
    b: str
    shared: int
    differing_positions: int
    pairs: list[ComparePair]


class BookletsIn(BaseModel):
    seed: int = 42


class BookletsOut(BaseModel):
    count: int
    sets: list[str]
    pdf_url: str
    sample_booklet_ids: list[int]


class VerifyIn(BaseModel):
    qr_payload: str = Field(min_length=3, max_length=200)


class VerifyOut(BaseModel):
    valid: bool
    booklet_id: int | None = None


@router.post("/codebook/generate", response_model=CodebookOut)
def generate_codebook(
    body: CodebookIn, user: models.User = require_role("admin"), db: Session = Depends(get_db)
) -> CodebookOut:
    try:
        out = codebook.generate(db, user, body.seed, body.min_hamming, body.decoys_per_user)
    except RuntimeError as exc:
        raise HTTPException(409, {"rule": "min_hamming", "message": str(exc)}) from exc
    return CodebookOut(**out)


@router.get("/copies/compare", response_model=CompareOut)
def compare(
    a: str, b: str, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> CompareOut:
    """Two insiders' copies of the questions they share: same questions, different DNA."""
    ua, ub = (db.scalar(select(models.User).where(models.User.code == c)) for c in (a, b))
    if ua is None or ub is None:
        raise HTTPException(404, "No such user")
    ia = {i["question_id"]: i for i in copies.copy_items(db, ua)}
    ib = {i["question_id"]: i for i in copies.copy_items(db, ub)}
    book = codebook.codebook(db)
    pairs = []
    for qid in sorted(set(ia) & set(ib), key=lambda q: ia[q]["code"]):
        va = book.get(a, {}).get(uuid.UUID(qid), (0, []))
        vb = book.get(b, {}).get(uuid.UUID(qid), (0, []))
        pairs.append(
            ComparePair(
                question_id=qid,
                code=ia[qid]["code"],
                a_text=ia[qid]["text"],
                b_text=ib[qid]["text"],
                a_options=ia[qid]["options"],
                b_options=ib[qid]["options"],
                same_version=va[0] == vb[0],
                same_order=va[1] == vb[1],
            )
        )
    pairs.sort(key=lambda p: (p.same_version, p.same_order, p.code))  # numeric versions first
    diff = sum(1 for p in pairs if not (p.same_version and p.same_order))
    return CompareOut(a=a, b=b, shared=len(pairs), differing_positions=diff, pairs=pairs)


@router.get("/copies/{user_code}.pdf")
def copy_pdf(
    user_code: str, user: models.User = require_role("admin"), db: Session = Depends(get_db)
) -> Response:
    try:
        pdf = copies.render_copy(db, user_code, "pdf")
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="copy-{user_code}.pdf"'},
    )


@router.get("/copies/{user_code}", response_model=CopyOut)
def copy_view(
    user_code: str, user: models.User = require_role(), db: Session = Depends(get_db)
) -> CopyOut:
    if user.role != "admin" and user.code != user_code:
        raise HTTPException(403, "Only the holder or HQ can open this copy")
    try:
        return CopyOut(**copies.copy_view(db, user_code))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/booklets/generate/{paper_id}", response_model=BookletsOut)
def generate_booklets(
    paper_id: uuid.UUID,
    body: BookletsIn,
    user: models.User = require_role("admin", "printer"),
    db: Session = Depends(get_db),
) -> BookletsOut:
    try:
        out = booklets.generate(db, user, paper_id, body.seed)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return BookletsOut(
        count=out["count"],
        sets=out["sets"],
        sample_booklet_ids=out["sample_booklet_ids"],
        pdf_url=f"/api/booklets/sample/{paper_id}.pdf",
    )


@router.get("/booklets/sample/{paper_id}.pdf")
def sample_pdf(
    paper_id: uuid.UUID,
    user: models.User = require_role("admin", "printer", "investigator"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        return Response(booklets.sample_pdf(db, paper_id), media_type="application/pdf")
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/booklets/verify-qr", response_model=VerifyOut)
def verify_qr(
    body: VerifyIn, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> VerifyOut:
    bid = booklets.verify(db, body.qr_payload)
    return VerifyOut(valid=bid is not None, booklet_id=bid)


@router.get("/booklets/{booklet_id}/page/{page}.png")
def booklet_page(
    booklet_id: int,
    page: int,
    user: models.User = require_role(*DESK),
    db: Session = Depends(get_db),
) -> Response:
    try:
        return Response(booklets.render_booklet_page(db, booklet_id, page), media_type="image/png")
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/booklets/{booklet_id}", response_model=Booklet)
def get_booklet(
    booklet_id: int, user: models.User = require_role(*DESK), db: Session = Depends(get_db)
) -> Any:
    b = booklets.lookup_booklet(db, booklet_id)
    if b is None:
        raise HTTPException(404, "No such booklet")
    return b


# --------------------------------------------------------------------------- expert sign-off


class VersionOut(BaseModel):
    variant_index: int
    text: str
    options: list[str]
    answer: int


class SignoffItem(BaseModel):
    question_id: str
    code: str
    subject: str
    topic: str
    difficulty: int
    versions: list[VersionOut]
    notes: list[str]


class SignoffCounts(BaseModel):
    variant_questions: int
    signed_off: int
    pending: int


class SignoffIn(BaseModel):
    decision: Literal["approve", "revise"]
    note: str | None = Field(default=None, max_length=500)


@router.get("/signoff", response_model=list[SignoffItem])
def signoff_queue(
    user: models.User = require_role("moderator", "admin"), db: Session = Depends(get_db)
) -> Any:
    from app.dna.signoff import queue

    return queue(db, user)


@router.get("/signoff/counts", response_model=SignoffCounts)
def signoff_counts(
    user: models.User = require_role("moderator", "admin", "investigator"),
    db: Session = Depends(get_db),
) -> Any:
    from app.dna.signoff import counts

    return counts(db)


@router.post("/signoff/{question_id}", response_model=SignoffCounts)
def signoff(
    question_id: uuid.UUID,
    body: SignoffIn,
    user: models.User = require_role("moderator", "admin"),
    db: Session = Depends(get_db),
) -> Any:
    from app.dna.signoff import SignoffError, decide

    try:
        return decide(db, user, question_id, body.decision, body.note)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except SignoffError as exc:
        raise HTTPException(409, {"rule": "signoff", "message": str(exc)}) from exc
