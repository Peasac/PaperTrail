from __future__ import annotations

import hashlib

from app.ledger.merkle import merkle_root


def h(x: bytes) -> str:
    return hashlib.sha256(x).hexdigest()


def test_single_leaf_is_its_own_root() -> None:
    assert merkle_root([h(b"a")]) == h(b"a")


def test_two_and_three_leaves() -> None:
    a, b, c = h(b"a"), h(b"b"), h(b"c")
    ab = hashlib.sha256(bytes.fromhex(a) + bytes.fromhex(b)).digest()
    cc = hashlib.sha256(bytes.fromhex(c) * 2).digest()
    assert merkle_root([a, b]) == ab.hex()
    assert merkle_root([a, b, c]) == hashlib.sha256(ab + cc).hexdigest()


def test_any_change_changes_the_root() -> None:
    leaves = [h(bytes([i])) for i in range(7)]
    root = merkle_root(leaves)
    leaves[3] = h(b"x")
    assert merkle_root(leaves) != root
