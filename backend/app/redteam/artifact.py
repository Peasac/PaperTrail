"""What an attack works on and produces. Owner: P3."""

from __future__ import annotations

import io
import random
from dataclasses import dataclass, field, replace
from typing import Any

from app.radar.split import LeakQuestion, split_questions


@dataclass
class Artifact:
    kind: str  # "text" | "image"
    text: str = ""
    image: bytes | None = None
    source_users: list[str] = field(default_factory=list)
    booklet_id: int | None = None
    note: str = ""
    text_hi: str = ""  # the holder's Hindi version, if they translate

    def with_(self, **kw: Any) -> Artifact:
        return replace(self, **kw)

    def questions(self) -> list[LeakQuestion]:
        return split_questions(self.text)


def join(qs: list[LeakQuestion], renumber: bool = True) -> str:
    out = []
    for n, q in enumerate(qs, start=1):
        out.append(f"{n if renumber else q.index}. {q.text}")
        out += [f"({'ABCD'[k]}) {o}" for k, o in enumerate(q.options[:4])]
    return "\n".join(out) + "\n"


def handwriting(text: str, rng: random.Random) -> bytes:
    """Render text as a page of handwriting on ruled paper (Hershey script, jittered)."""
    import cv2
    import numpy as np

    lines: list[str] = []
    for raw in text.splitlines():
        words, cur = raw.split(), ""
        for wd in words:
            if len(cur) + len(wd) > 52:
                lines.append(cur)
                cur = "   " + wd
            else:
                cur = f"{cur} {wd}".strip() if cur.strip() else (cur + wd)
        lines.append(cur)
    lh = 58
    h = max(900, 80 + lh * len(lines))
    img = np.full((h, 1240, 3), (226, 236, 242), np.uint8)
    for y in range(80, h, lh):
        cv2.line(img, (0, y + 10), (1240, y + 10), (215, 200, 170), 1)
    cv2.line(img, (70, 0), (70, h), (170, 170, 230), 1)
    y = 70
    ink = (rng.randint(80, 110), rng.randint(30, 50), rng.randint(20, 40))
    for ln in lines:
        x = 86 + rng.randint(-4, 8)
        for word in ln.split(" "):
            if not word:
                x += 14
                continue
            scale = 1.0 + rng.uniform(-0.05, 0.06)
            cv2.putText(
                img,
                word,
                (x, y + rng.randint(-2, 2)),
                cv2.FONT_HERSHEY_SCRIPT_SIMPLEX,
                scale,
                ink,
                2,
                cv2.LINE_AA,
            )
            (w, _), _ = cv2.getTextSize(word + " ", cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, scale, 2)
            x += w + rng.randint(0, 4)
        y += lh
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    assert ok
    return bytes(buf)


def to_png(img: Any) -> bytes:
    from PIL import Image

    b = io.BytesIO()
    Image.fromarray(img).save(b, format="PNG")
    return b.getvalue()
