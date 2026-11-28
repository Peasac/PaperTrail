from __future__ import annotations

from app.core.ratelimit import SlidingWindowLimiter


def test_allow_counts_and_blocks() -> None:
    lim = SlidingWindowLimiter(3, 60)
    assert [lim.allow("ip") for _ in range(4)] == [True, True, True, False]
    assert lim.allow("other-ip")


def test_window_expires(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import app.core.ratelimit as rl

    t = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: t[0])
    lim = SlidingWindowLimiter(2, 60)
    lim.hit("ip")
    lim.hit("ip")
    assert lim.is_limited("ip")
    t[0] += 61
    assert not lim.is_limited("ip")
