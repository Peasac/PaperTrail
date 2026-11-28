"""Merkle root over a range of ledger hashes (for checkpoints)."""

from __future__ import annotations

import hashlib


def merkle_root(leaf_hashes_hex: list[str]) -> str:
    """Binary Merkle tree over hex SHA-256 leaves. An odd node is paired with itself.
    The root of an empty list is SHA256(b"")."""
    if not leaf_hashes_hex:
        return hashlib.sha256(b"").hexdigest()
    level = [bytes.fromhex(h) for h in leaf_hashes_hex]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest() for i in range(0, len(level), 2)]
    return level[0].hex()
