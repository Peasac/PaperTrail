"""Security primitives (PLAN section 5, provided by P1).

- JWT login tokens and role checks (`current_user`, `require_role`)
- AES-GCM per-question encryption with the key wrapped by MASTER_KEY
- HMAC-SHA256 signed QR payloads
- Ed25519 signatures for ledger events and checkpoints
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import uuid
from datetime import timedelta
from typing import Any

import jwt
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_unwrap, aes_key_wrap
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.db import models
from app.db.session import get_db

ROLES = (
    "setter",
    "moderator",
    "translator",
    "printer",
    "controller",
    "official",
    "investigator",
    "admin",
)
INSIDER_ROLES = ("setter", "moderator", "translator", "printer")

# --------------------------------------------------------------------------- base64url helpers


def b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64u_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# --------------------------------------------------------------------------- JWT and roles

_bearer = HTTPBearer(auto_error=False)


def create_token(user: models.User) -> str:
    issued = clock.real_now()
    claims: dict[str, Any] = {
        "sub": str(user.id),
        "code": user.code,
        "role": user.role,
        "iat": int(issued.timestamp()),
        "exp": int((issued + timedelta(minutes=settings.JWT_TTL_MINUTES)).timestamp()),
    }
    return jwt.encode(claims, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> models.User:
    """FastAPI dependency: the logged-in user, or 401."""
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    try:
        claims = decode_token(creds.credentials)
        user_id = uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
    user = db.get(models.User, user_id)
    if user is None or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    return user


def require_role(*roles: str) -> Any:
    """FastAPI dependency factory. Usage:

        @router.post("/papers/compile")
        def compile_paper(user: models.User = require_role("admin"), db: Session = Depends(get_db)):

    With no roles given, any logged-in user passes.
    """
    unknown = set(roles) - set(ROLES)
    if unknown:
        raise ValueError(f"Unknown roles: {sorted(unknown)}")

    def _check(user: models.User = Depends(current_user)) -> models.User:
        if roles and user.role not in roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Role '{user.role}' cannot do this (needs one of: {', '.join(roles)})",
            )
        return user

    return Depends(_check)


# --------------------------------------------------------------------------- AES-GCM questions


def encrypt_question(plaintext: bytes) -> tuple[bytes, bytes, bytes]:
    """Encrypt one question with its own random key.

    Returns (ciphertext, nonce, wrapped_key). The per-question key is wrapped
    with MASTER_KEY using AES key wrap (RFC 3394).
    """
    key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, None)
    wrapped = aes_key_wrap(settings.master_key, key)
    return ciphertext, nonce, wrapped


def decrypt_question(ciphertext: bytes, nonce: bytes, wrapped_key: bytes) -> bytes:
    key = aes_key_unwrap(settings.master_key, wrapped_key)
    return AESGCM(key).decrypt(nonce, ciphertext, None)


# --------------------------------------------------------------------------- HMAC QR

QR_MAC_BYTES = 10


def _qr_mac(object_id: str) -> bytes:
    return hmac.new(settings.qr_hmac_key, object_id.encode(), hashlib.sha256).digest()[
        :QR_MAC_BYTES
    ]


def sign_qr(object_id: str) -> str:
    """`base64url(id) + "." + base64url(HMAC_SHA256(QR_KEY, id)[:10])` (guide 8.6)."""
    return f"{b64u_encode(object_id.encode())}.{b64u_encode(_qr_mac(object_id))}"


def verify_qr(payload: str) -> str | None:
    """Return the object id if the payload is genuine, else None.

    The whole payload must equal the canonical signed form (constant-time
    compare), so even a retyped character that decodes to the same bytes fails.
    """
    try:
        id_part = payload.strip().split(".", 1)[0]
        object_id = b64u_decode(id_part).decode()
    except (ValueError, UnicodeDecodeError):
        return None
    if hmac.compare_digest(payload.strip().encode(), sign_qr(object_id).encode()):
        return object_id
    return None


# --------------------------------------------------------------------------- Ed25519


def _private_key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(settings.ledger_seed)


def sign_bytes(data: bytes) -> str:
    """Ed25519 signature, base64 (standard alphabet)."""
    return base64.b64encode(_private_key().sign(data)).decode("ascii")


def public_key_b64() -> str:
    raw = _private_key().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def verify_signature(data: bytes, signature_b64: str, public_key_b64_: str | None = None) -> bool:
    pub_raw = base64.b64decode(public_key_b64_ or public_key_b64())
    try:
        Ed25519PublicKey.from_public_bytes(pub_raw).verify(base64.b64decode(signature_b64), data)
        return True
    except (InvalidSignature, ValueError):
        return False


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
