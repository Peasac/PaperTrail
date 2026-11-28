"""Read the typography fingerprint (dna/typography.py) from a booklet page image. Owner: P3.

Works on clean scans and screenshots: find the text lines, measure where each
answer-option line starts to a fraction of a pixel, remove any smooth slant
(a page photographed at an angle), and correlate the left/right pattern with
every booklet's keyed code. A booklet is named only when its pattern clearly
beats every other booklet; otherwise the answer is "not readable".

Honest limits: phone photos blur the sub-point shifts away, wrapped option lines
break the line count, and a page cropped above its first options cannot be read.
"""

from __future__ import annotations

from typing import Any

import numpy as np

MIN_LINES = 16  # fewer option lines than this: not enough to tell 900 booklets apart
MIN_CORR = 0.75  # the best booklet's correlation must be at least this ...
MIN_MARGIN = 0.25  # ... and this much ahead of the runner-up


def _gray(img: Any) -> np.ndarray:
    a = np.asarray(img)
    if a.ndim == 3:
        a = a[..., :3].mean(axis=2)
    return a.astype(np.float32)


def _ink(g: np.ndarray) -> np.ndarray:
    """0 (paper) .. 1 (ink), flattening uneven light and JPEG noise; non-paper is 0."""
    import cv2

    bg = cv2.dilate(g, np.ones((15, 15), np.uint8))  # text removed: the paper's brightness
    bg = cv2.GaussianBlur(bg, (31, 31), 0)
    ink = 1.0 - np.clip(g / np.maximum(bg, 1.0), 0.0, 1.0)
    # outside the page (a photo's border) and a band along the page edge carry no text
    mask = (bg >= 0.6 * float(np.percentile(bg, 95))).astype(np.uint8)
    page = np.asarray(cv2.erode(mask, np.ones((25, 25), np.uint8)))
    ink[page == 0] = 0.0
    h, w = ink.shape
    my, mx = max(int(h * 0.02), 2), max(int(w * 0.03), 2)  # the image's own edges
    ink[:my], ink[-my:], ink[:, :mx], ink[:, -mx:] = 0.0, 0.0, 0.0, 0.0
    return np.clip((ink - 0.12) / 0.88, 0.0, 1.0)


def _lines(ink: np.ndarray) -> list[tuple[int, int]]:
    """Row bands that contain text."""
    rows = (ink > 0.35).sum(axis=1)
    on = rows > max(1, ink.shape[1] * 0.01)
    bands, start = [], None
    for y, v in enumerate(on):
        if v and start is None:
            start = y
        elif not v and start is not None:
            if y - start >= 3:
                bands.append((start, y))
            start = None
    return bands


def _left_edge(ink: np.ndarray, y0: int, y1: int) -> float | None:
    """Sub-pixel x where the line's ink starts (first glyph's left edge)."""
    prof = ink[y0:y1].mean(axis=0)
    hits = np.nonzero(prof > 0.02)[0]
    if hits.size == 0:
        return None
    c0 = int(hits[0])
    peak = float(prof[c0 : c0 + 4].max())
    t = 0.5 * peak
    c = c0
    while c < prof.size - 1 and prof[c] < t:
        c += 1
    lo, hi = float(prof[c - 1]) if c > 0 else 0.0, float(prof[c])
    return (c - 1) + (t - lo) / (hi - lo) if hi > lo else float(c)


def option_offsets(img: Any) -> np.ndarray:
    """Left-edge residual of every option line, top to bottom (pixels, slant removed)."""
    full = _ink(_gray(img))
    w = full.shape[1]
    # work in a narrow strip where lines start: a slanted photo makes long rows of text
    # overlap, a short stretch of each row does not
    cols = np.nonzero((full > 0.35).sum(axis=0) > full.shape[0] * 0.01)[0]
    if cols.size == 0:
        return np.zeros(0)
    x0 = max(int(cols[0]) - 6, 0)
    ink = full[:, x0 : x0 + max(int(w * 0.12), 40)]
    lines = []
    for y0, y1 in _lines(ink):
        x = _left_edge(ink, y0, y1)
        if x is not None:
            lines.append(((y0 + y1) / 2, x + x0))
    if len(lines) < MIN_LINES:
        return np.zeros(0)
    ys = np.array([y for y, _ in lines])
    xs = np.array([x for _, x in lines])
    # two indents: question lines (left) and option lines (14 pt further right)
    q = np.percentile(xs, 10)
    gap = np.median(xs[xs > q + 3]) - q if np.any(xs > q + 3) else 0.0
    if gap < 4:
        return np.zeros(0)
    opt = (xs > q + gap * 0.5) & (xs < q + gap * 1.6)
    if opt.sum() < MIN_LINES:
        return np.zeros(0)
    oy, ox = ys[opt], xs[opt]
    # model: x = slant(y) + d * sign. Fit the slant (a page photographed at an angle),
    # split the residuals at their largest gap, refit with the two levels, repeat.
    a, b = np.polyfit(oy, ox, 1)
    r = ox - (a * oy + b)
    for _ in range(4):
        sign = np.where(r > _split(r), 1.0, -1.0)
        design = np.column_stack([oy, np.ones_like(oy), sign])
        (a, b, d), *_ = np.linalg.lstsq(design, ox, rcond=None)
        r = ox - (a * oy + b)
    return np.asarray(r - _split(r))


def _split(r: np.ndarray) -> float:
    """Threshold between the two indent levels: the middle of the widest gap."""
    v = np.sort(r)
    if v.size < 2:
        return 0.0
    lo, hi = int(v.size * 0.1), int(np.ceil(v.size * 0.9))
    gaps = np.diff(v[lo:hi]) if hi - lo > 1 else np.diff(v)
    k = int(np.argmax(gaps)) + (lo if hi - lo > 1 else 0)
    return float((v[k] + v[k + 1]) / 2)


def decode(img: Any, candidates: list[int]) -> dict[str, Any] | None:
    """{booklet_id, score, margin, lines} if one booklet's pattern clearly fits, else None."""
    from app.dna.typography import code

    r = option_offsets(img)
    n = int(r.size)
    if n < MIN_LINES or not candidates:
        return None
    s = np.where(r > 0, 1.0, -1.0)
    m = np.array([code(c, n) for c in candidates], dtype=np.float32)
    corr = (m @ s) / n
    order = np.argsort(-corr)
    best = float(corr[order[0]])
    runner = float(corr[order[1]]) if len(order) > 1 else -1.0
    out = {
        "booklet_id": int(candidates[int(order[0])]),
        "score": round(best, 3),
        "margin": round(best - runner, 3),
        "lines": n,
    }
    if best < MIN_CORR or best - runner < MIN_MARGIN:
        return None
    return out
