"""OCR: PaddleOCR when installed, Tesseract (eng+hin) otherwise. Owner: P3."""

from __future__ import annotations

from typing import Any

from app.core.config import settings


def engine_name() -> str:
    if settings.OCR_ENGINE == "paddle":
        try:
            import paddleocr  # noqa: F401

            return "paddle"
        except ImportError:
            pass
    return "tesseract"


def has_language(code: str) -> bool:
    """Is Tesseract installed with this language's data (e.g. "hin")?"""
    try:
        import pytesseract

        return code in pytesseract.get_languages(config="")
    except Exception:  # noqa: BLE001 - no tesseract binary
        return False


def read(img: Any) -> str:
    if engine_name() == "paddle":
        return _paddle(img)
    return _tesseract(img)


def _tesseract(img: Any) -> str:
    import pytesseract

    langs = pytesseract.get_languages(config="")
    lang = "eng+hin" if "hin" in langs else "eng"
    text: str = pytesseract.image_to_string(img, lang=lang, config="--psm 4")
    return text


_paddle_model: Any = None


def _paddle(img: Any) -> str:
    global _paddle_model
    from paddleocr import PaddleOCR

    if _paddle_model is None:
        _paddle_model = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    res = _paddle_model.ocr(img, cls=True)
    lines = [ln[1][0] for page in (res or []) for ln in (page or [])]
    return "\n".join(lines)
