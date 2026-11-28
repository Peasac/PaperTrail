"""Encrypted question content. Owner: P2.

Each question (its canonical version) and each variant is stored as AES-GCM
ciphertext with its own key (core.security.encrypt_question). These helpers are
the only place that turns rows back into plain text, and they keep a small
in-process cache because the forensics code reads the whole bank repeatedly.
"""

from __future__ import annotations

import json
import uuid
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_question, encrypt_question
from app.db import models


def seal(content: dict[str, Any]) -> tuple[bytes, bytes, bytes]:
    """{text, options, answer, numbers} -> (ciphertext, nonce, wrapped_key)."""
    body = {k: content[k] for k in ("text", "options", "answer", "numbers")}
    return encrypt_question(json.dumps(body, ensure_ascii=False, sort_keys=True).encode())


@lru_cache(maxsize=4096)
def _open(ciphertext: bytes, nonce: bytes, wrapped_key: bytes) -> str:
    return decrypt_question(ciphertext, nonce, wrapped_key).decode()


def open_row(row: models.Question | models.Variant | models.Translation) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_open(row.ciphertext, row.nonce, row.wrapped_key))
    return data


def question_content(db: Session, question_id: uuid.UUID, variant_index: int = 0) -> dict[str, Any]:
    """Plain content of one version. Variant 0 is the canonical version candidates get."""
    if variant_index:
        v = db.scalar(
            select(models.Variant).where(
                models.Variant.question_id == question_id,
                models.Variant.variant_index == variant_index,
            )
        )
        if v is None:
            raise LookupError(f"question {question_id} has no variant {variant_index}")
        return open_row(v)
    q = db.get(models.Question, question_id)
    if q is None:
        raise LookupError(f"no question {question_id}")
    return open_row(q)


def permute(options: list[str], answer: int, perm: list[int]) -> tuple[list[str], int]:
    """Show options in the order `perm` (perm[j] = index of the option printed j-th)."""
    shown = [options[i] for i in perm]
    return shown, perm.index(answer)
