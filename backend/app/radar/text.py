"""Text helpers shared by LeakRadar and the Red Team. Owner: P3."""

from __future__ import annotations

import re
import unicodedata

NUM = re.compile(r"(?<![A-Za-z])(\d+(?:\.\d+)?)(?:\s*[x×]\s*10\^(-?\d+))?")
# options (A)-(D), 1-4, or Hindi (क)-(घ); OCR reads (C) as (0)
OPTION = re.compile(r"^\s*[\(\[]?([A-Da-d1-4O0कखगघ])[\)\].:]\s+(.*)$")
QSTART = re.compile(r"^\s*(?:Q\.?\s*|प्रश्न\s*|प्र\.\s*)?(\d{1,3})\s*[.):]\s*(.*)$", re.I)
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalise(text: str) -> str:
    """Lower-case, unify unicode (OCR gives odd glyphs), collapse spaces."""
    t = unicodedata.normalize("NFKC", text).translate(DEVANAGARI_DIGITS)
    t = t.replace("–", "-").replace("—", "-").replace("’", "'").replace("Ω", " ohm ")
    t = re.sub(r"\s+", " ", t)
    return t.strip().lower()


def numbers(text: str) -> list[float]:
    """Every number in the text, with 'a × 10^b' read as one value."""
    out: list[float] = []
    for m in NUM.finditer(text.translate(DEVANAGARI_DIGITS).replace(",", "")):
        try:
            v = float(m.group(1))
        except ValueError:
            continue
        if m.group(2):
            v *= 10 ** int(m.group(2))
        out.append(v)
    return out


def close(a: float, b: float) -> bool:
    return abs(a - b) <= max(1e-9, 0.006 * max(abs(a), abs(b)))
