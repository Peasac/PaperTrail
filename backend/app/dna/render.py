"""PDF and PNG rendering for insider copies and candidate booklets. Owner: P2.

Uses PyMuPDF's Story (HTML + CSS laid out on A4), then draws the visible ID
layers on top: the faint overlay on insider copies, the signed QR and the
booklet number on candidate booklets.
"""

from __future__ import annotations

import html
import io
import re
from dataclasses import dataclass

INK = (0x29 / 255, 0x09 / 255, 0x07 / 255)
UMBER = (0x57 / 255, 0x47 / 255, 0x3A / 255)
LETTERS = "ABCD"

CSS = """
* { font-family: sans-serif; color: #290907; }
body { font-size: 10pt; line-height: 1.35; }
h1 { font-size: 13pt; margin: 0 0 2pt 0; }
.meta { font-size: 8pt; color: #57473A; margin-bottom: 8pt; }
.sec { font-size: 9pt; font-weight: bold; color: #57473A; margin: 10pt 0 4pt 0;
       border-bottom: 0.6pt solid #57473A; }
.q { margin: 0 0 7pt 0; }
.n { font-weight: bold; }
.opt { margin: 1pt 0 0 14pt; font-size: 9.5pt; }
table { border-collapse: collapse; width: 100%; font-size: 8pt; margin: 4pt 0; }
th { text-align: left; color: #57473A; border-bottom: 0.6pt solid #57473A; padding: 2pt; }
td { padding: 2pt; border-bottom: 0.3pt solid #D0D5CE; }
p { margin: 3pt 0; }
.notice { border: 0.8pt solid #290907; padding: 4pt; }
"""


@dataclass
class Item:
    number: int
    text: str
    options: list[str]
    section: str | None = None


def _sup(s: str) -> str:
    return re.sub(r"10\^(-?\d+)", r"10<sup>\1</sup>", html.escape(s))


def items_html(
    title: str, meta: str, items: list[Item], opt_shifts: list[float] | None = None
) -> str:
    """opt_shifts: indent offset (pt) for every option line in reading order (booklets'
    typography fingerprint, dna/typography.py); None keeps the plain 14 pt indent."""
    out = [f"<h1>{html.escape(title)}</h1><div class='meta'>{html.escape(meta)}</div>"]
    section = None
    g = 0
    for it in items:
        if it.section and it.section != section:
            section = it.section
            out.append(f"<div class='sec'>{html.escape(section)}</div>")
        parts = []
        for k, o in enumerate(it.options):
            style = ""
            if opt_shifts is not None and g < len(opt_shifts):
                style = f" style='margin-left:{14 + opt_shifts[g]:.2f}pt'"
            g += 1
            parts.append(f"<div class='opt'{style}>({LETTERS[k]}) {_sup(o)}</div>")
        opts = "".join(parts)
        out.append(
            f"<div class='q'><span class='n'>{it.number}.</span> {_sup(it.text)}{opts}</div>"
        )
    return "".join(out)


def story_pdf(body_html: str, top: float = 54, bottom: float = 54) -> bytes:
    import pymupdf as fitz

    buf = io.BytesIO()
    story = fitz.Story(html=body_html, user_css=CSS)
    writer = fitz.DocumentWriter(buf)
    page_rect = fitz.paper_rect("a4")
    where = fitz.Rect(48, top, page_rect.width - 48, page_rect.height - bottom)
    more = 1
    while more:
        dev = writer.begin_page(page_rect)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return buf.getvalue()


def add_overlay(pdf: bytes, text: str) -> bytes:
    """Faint diagonal deterrent text across every page (guide module 3: visible overlay)."""
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    for page in list(doc.pages()):
        r = page.rect
        for row in range(7):
            for col in range(2):
                p = fitz.Point(40 + col * 300 - (row % 2) * 120, 120 + row * 115)
                page.insert_text(
                    p,
                    text,
                    fontsize=11,
                    color=UMBER,
                    fill_opacity=0.16,
                    stroke_opacity=0.16,
                    morph=(p, fitz.Matrix(-28)),
                )
        page.insert_text(fitz.Point(48, r.height - 24), text, fontsize=7, color=UMBER)
    out = doc.tobytes(deflate=True)
    doc.close()
    return out


def qr_png(payload: str, box: int = 6) -> bytes:
    import qrcode

    img = qrcode.make(payload, box_size=box, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def add_booklet_marks(
    pdf: bytes, booklet_id: int, set_code: str, qr_payload: str, centre: str, room: str
) -> bytes:
    """Booklet number box, set letter and signed QR in the top right of every page."""
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    qr = qr_png(qr_payload)
    for i, page in enumerate(list(doc.pages())):
        w = page.rect.width
        page.insert_image(fitz.Rect(w - 108, 14, w - 48, 74), stream=qr)
        box = fitz.Rect(w - 210, 22, w - 116, 50)
        page.draw_rect(box, color=INK, width=0.8)
        page.insert_textbox(
            box + (0, 5, 0, 0), f"{booklet_id}", fontsize=14, fontname="cour", color=INK, align=1
        )
        page.insert_text(
            fitz.Point(w - 210, 62), f"Booklet no. · Set {set_code}", fontsize=7, color=UMBER
        )
        page.insert_text(
            fitz.Point(48, page.rect.height - 24),
            f"Centre {centre} · Room {room} · Set {set_code} · page {i + 1} of {len(doc)}",
            fontsize=7,
            color=UMBER,
        )
    out = doc.tobytes(deflate=True)
    doc.close()
    return out


def page_png(pdf: bytes, page: int = 1, dpi: int = 120) -> bytes:
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    if not 1 <= page <= len(doc):
        doc.close()
        raise LookupError(f"page {page} out of range (1..{len(doc)})")
    png: bytes = doc[page - 1].get_pixmap(dpi=dpi).tobytes("png")
    doc.close()
    return png


def merge(pdfs: list[bytes]) -> bytes:
    import pymupdf as fitz

    out = fitz.open()
    for p in pdfs:
        with fitz.open(stream=p, filetype="pdf") as d:
            out.insert_pdf(d)
    data = out.tobytes(deflate=True)
    out.close()
    return data
