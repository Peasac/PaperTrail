from __future__ import annotations

import pytest
from cryptography.exceptions import InvalidTag

from app.core import security
from app.core.security import b64u_encode


def test_qr_round_trip() -> None:
    payload = security.sign_qr("E-4471")
    assert security.verify_qr(payload) == "E-4471"


@pytest.mark.parametrize(
    "mangle",
    [
        lambda p: p[:-1] + ("A" if p[-1] != "A" else "B"),  # one character retyped
        lambda p: b64u_encode(b"E-4472") + "." + p.split(".")[1],  # id swapped, old MAC
        lambda p: p.split(".")[0],  # MAC missing
        lambda p: "not a qr",
        lambda p: "",
    ],
)
def test_forged_or_retyped_qr_fails(mangle) -> None:  # type: ignore[no-untyped-def]
    assert security.verify_qr(mangle(security.sign_qr("E-4471"))) is None


def test_booklet_ids_are_strings_in_qr() -> None:
    assert security.verify_qr(security.sign_qr(str(7731))) == "7731"


def test_question_encryption_round_trip() -> None:
    ct, nonce, wrapped = security.encrypt_question(b'{"text": "A car covers 100 m in 20 s"}')
    assert b"car" not in ct
    assert (
        security.decrypt_question(ct, nonce, wrapped) == b'{"text": "A car covers 100 m in 20 s"}'
    )


def test_each_question_gets_its_own_key() -> None:
    a = security.encrypt_question(b"same")
    b = security.encrypt_question(b"same")
    assert a[2] != b[2] and a[0] != b[0]


def test_tampered_ciphertext_is_rejected() -> None:
    ct, nonce, wrapped = security.encrypt_question(b"secret")
    with pytest.raises(InvalidTag):
        security.decrypt_question(bytes([ct[0] ^ 1]) + ct[1:], nonce, wrapped)


def test_ed25519_sign_verify() -> None:
    sig = security.sign_bytes(b"hello")
    assert security.verify_signature(b"hello", sig)
    assert not security.verify_signature(b"hellO", sig)


def test_unknown_role_is_a_programming_error() -> None:
    with pytest.raises(ValueError):
        security.require_role("superuser")
