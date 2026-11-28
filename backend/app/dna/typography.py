"""Typography fingerprint: a hidden booklet ID layer in the layout itself. Owner: P2.

Every answer-option line on a booklet page is indented by 14 pt plus or minus a
fraction of a point (SHIFT_PT). The pattern of pluses and minuses is a keyed code
derived from the booklet number, so a clean scan or screenshot of a page, even
with the QR cut off, still says which booklet it came from (radar/typography.py
reads it). Candidates still get identical questions in their set's order
(CLAUDE.md rule 6): only the indent of option lines moves, by far less than a
character width.

The code restarts on every page (the decoder cannot know which page it sees), so
each page carries the same pattern for its first option lines.
"""

from __future__ import annotations

import hashlib
import hmac

from app.core.config import settings

SHIFT_PT = 0.75  # a quarter of a "0" at 9.5 pt; invisible to the eye
BASE_INDENT_PT = 14.0
CODE_LEN = 128  # more than the option lines on any page


def _key() -> bytes:
    import base64

    raw = settings.QR_HMAC_KEY_B64 or ""
    try:
        return base64.b64decode(raw) or b"papertrail-typography"
    except ValueError:
        return raw.encode() or b"papertrail-typography"


def code(booklet_id: int, n: int = CODE_LEN) -> list[int]:
    """+1 / -1 per option line on a page, from a keyed hash of the booklet number."""
    bits: list[int] = []
    counter = 0
    while len(bits) < n:
        digest = hmac.new(_key(), f"typo:{booklet_id}:{counter}".encode(), hashlib.sha256).digest()
        for byte in digest:
            for k in range(8):
                bits.append(1 if (byte >> k) & 1 else -1)
        counter += 1
    return bits[:n]


def option_shifts(booklet_id: int, per_page: list[int]) -> list[float]:
    """Indent offsets (pt) for every option in reading order, given options per page."""
    c = code(booklet_id)
    out: list[float] = []
    for count in per_page:
        out += [SHIFT_PT * c[j % CODE_LEN] for j in range(count)]
    return out


def options_per_page(pdf: bytes) -> list[int]:
    """How many option lines ("(A) ...") each page of a rendered booklet holds."""
    import pymupdf as fitz

    counts: list[int] = []
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        for page in doc:
            n = 0
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(s["text"] for s in line["spans"]).lstrip()
                    if len(text) > 3 and text[0] == "(" and text[2] == ")" and text[1] in "ABCD":
                        n += 1
            counts.append(n)
    return counts
