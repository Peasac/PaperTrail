"""Split leaked text into questions by their numbering. Owner: P3.

Handles "12.", "12)", "Q12.", "Q 12:" and "प्रश्न 12." at the start of a line (Devanagari
digits too), option lines like "(A) 250 g", "A) 250 g", "a. 250 g", "(क) 250 g", and text
with no numbering at all (one block per blank-line paragraph).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.radar.text import DEVANAGARI_DIGITS, OPTION, QSTART


@dataclass
class LeakQuestion:
    index: int
    text: str
    options: list[str] = field(default_factory=list)

    @property
    def full(self) -> str:
        return " ".join([self.text, *self.options])


def split_questions(raw: str) -> list[LeakQuestion]:
    raw = raw.translate(DEVANAGARI_DIGITS)
    lines = [ln.rstrip() for ln in raw.replace("\r", "").split("\n")]
    out: list[LeakQuestion] = []
    cur: LeakQuestion | None = None
    numbered = any(QSTART.match(ln) for ln in lines)
    if not numbered:
        blocks = [b.strip() for b in raw.split("\n\n") if len(b.strip()) > 20]
        return [LeakQuestion(i + 1, " ".join(b.split())) for i, b in enumerate(blocks)]
    for ln in lines:
        if not ln.strip():
            continue
        q = QSTART.match(ln)
        o = OPTION.match(ln)
        # "2. ..." could be an option numbered 1-4 or the next question: it is the next
        # question when it continues the numbering or the current one has its options
        next_q = (
            cur is None or int(q.group(1)) == cur.index + 1 or len(cur.options) >= 4 if q else False
        )
        if q and (not o or next_q):
            if cur is not None:
                out.append(cur)
            cur = LeakQuestion(int(q.group(1)), q.group(2).strip())
        elif o and cur is not None:
            cur.options.append(o.group(2).strip())
        elif cur is not None:
            if cur.options:
                cur.options[-1] += " " + ln.strip()
            else:
                cur.text += " " + ln.strip()
    if cur is not None:
        out.append(cur)
    return [q for q in out if len(q.text) >= 8 or q.options]
