"""Demo-aware clock.

Every module must call `now()` instead of `datetime.now()` so the demo can
fast-forward time (for example, to make SealChain raise "opening not scanned").
The offset is kept in memory and persisted by `app.platform.service` so it
survives a backend reload.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

_lock = threading.Lock()
_offset = timedelta(0)


def real_now() -> datetime:
    """Wall-clock UTC time. Only the clock and the ledger checkpoint job use this."""
    return datetime.now(UTC)


def now() -> datetime:
    """Demo-aware current time, timezone-aware UTC."""
    return real_now() + _offset


def offset() -> timedelta:
    return _offset


def set_offset(value: timedelta) -> None:
    global _offset
    with _lock:
        _offset = value


def advance(minutes: float) -> datetime:
    set_offset(_offset + timedelta(minutes=minutes))
    return now()


def set_to(at: datetime) -> datetime:
    set_offset(to_utc(at) - real_now())
    return now()


def reset() -> datetime:
    set_offset(timedelta(0))
    return now()


def to_utc(dt: datetime) -> datetime:
    """Normalise to aware UTC. Naive values (e.g. read back from SQLite) are treated as UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def iso(dt: datetime) -> str:
    """Canonical ISO 8601 UTC string with microseconds and a trailing Z."""
    return to_utc(dt).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
