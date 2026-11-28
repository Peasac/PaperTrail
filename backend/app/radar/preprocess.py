"""Image intake for LeakRadar: clean-up, perceptual hash, QR decode. Owner: P3."""

from __future__ import annotations

from typing import Any


def kind_of(data: bytes) -> str:
    """Decide by content, never by file name."""
    if data[:4] == b"%PDF":
        return "pdf"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "unknown"


def load(data: bytes) -> Any:
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("not a readable image")
    return img


def pdf_pages(data: bytes, dpi: int = 160) -> tuple[str, list[Any]]:
    """(text layer, page images) of a PDF."""
    import cv2
    import numpy as np
    import pymupdf as fitz

    text, imgs = [], []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for page in list(doc.pages())[:12]:
            text.append(page.get_text())
            png = page.get_pixmap(dpi=dpi).tobytes("png")
            imgs.append(cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR))
    return "\n".join(text), imgs


def clean(img: Any) -> Any:
    """Greyscale, upscale small images, even out contrast, straighten small tilts."""
    import cv2
    import numpy as np

    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    h, w = g.shape[:2]
    if max(h, w) < 1600:
        f = 1600 / max(h, w)
        g = cv2.resize(g, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    g = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(g)
    # deskew from the text pixels
    bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    pts = np.column_stack(np.where(bw > 0))
    if len(pts) > 500:
        angle = cv2.minAreaRect(pts[:, ::-1].astype(np.float32))[-1]
        angle = angle - 90 if angle > 45 else angle
        if 0.3 < abs(angle) < 12:
            hh, ww = g.shape[:2]
            m = cv2.getRotationMatrix2D((ww / 2, hh / 2), angle, 1.0)
            g = cv2.warpAffine(g, m, (ww, hh), flags=cv2.INTER_CUBIC, borderValue=255)
    return g


def phash(img: Any) -> str:
    import cv2
    import imagehash
    from PIL import Image

    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if img.ndim == 3 else img
    return str(imagehash.phash(Image.fromarray(rgb)))


def phash_distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def decode_qr(img: Any) -> list[str]:
    """Every QR payload found (tries the original, a sharpened and an upscaled copy)."""
    import cv2

    det = cv2.QRCodeDetector()
    found: list[str] = []
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    tries = [
        g,
        cv2.resize(g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC),
        cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1],
    ]
    h, w = g.shape[:2]
    tries.append(
        cv2.resize(g[: h // 3, w // 2 :], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    )  # top-right corner
    for t in tries:
        try:
            ok, vals, _, _ = det.detectAndDecodeMulti(t)
        except cv2.error:
            ok, vals = False, ()
        if ok:
            found += [v for v in vals if v]
        if found:
            break
        val, _, _ = det.detectAndDecode(t)
        if val:
            found.append(val)
            break
    return list(dict.fromkeys(found))
