"""Which matching and OCR engines this build is using, in plain words. Owner: P3.

Matching uses the multilingual sentence-transformer only when the package is
installed *and* its weights are in MODELS_DIR (`python -m app.cli models --download`
fetches them once, with internet). Otherwise LeakRadar uses a local character
n-gram text model. OCR uses PaddleOCR when OCR_ENGINE=paddle and it is installed,
otherwise Tesseract. Nothing here downloads anything.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from app.core.config import settings

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
MODEL_REPO = f"sentence-transformers/{MODEL_NAME}"


def model_dir() -> Path:
    return Path(settings.MODELS_DIR) / MODEL_NAME


def _installed(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def matching() -> dict[str, Any]:
    has_pkg = _installed("sentence_transformers")
    has_weights = (model_dir() / "config.json").exists() or (model_dir() / "modules.json").exists()
    if has_pkg and has_weights:
        return {
            "engine": "embedding",
            "label": "Matching: multilingual embeddings",
            "detail": f"{MODEL_NAME}, from {model_dir()}",
        }
    why = (
        "sentence-transformers is not installed"
        if not has_pkg
        else f"model weights not found in {model_dir()}"
    )
    return {
        "engine": "tfidf",
        "label": "Matching: local text model",
        "detail": f"character n-grams with numbers masked ({why})",
    }


def tesseract_languages() -> list[str]:
    try:
        import pytesseract

        return sorted(pytesseract.get_languages(config=""))
    except Exception:  # noqa: BLE001 - no tesseract binary
        return []


def ocr() -> dict[str, Any]:
    if settings.OCR_ENGINE == "paddle" and _installed("paddleocr"):
        return {
            "engine": "paddle",
            "label": "OCR: PaddleOCR (English)",
            "detail": "PaddleOCR English model; Hindi photos need Tesseract's hin data",
        }
    langs = tesseract_languages()
    if not langs:
        return {
            "engine": "none",
            "label": "OCR: not installed",
            "detail": "Tesseract was not found: photos cannot be read (text and PDF still work)",
        }
    names = [n for c, n in (("eng", "English"), ("hin", "Hindi")) if c in langs]
    return {
        "engine": "tesseract",
        "label": f"OCR: Tesseract ({' + '.join(names) or ', '.join(langs[:3])})",
        "detail": "Tesseract "
        + ("eng+hin" if "hin" in langs else "eng only: Hindi photos need the hin data"),
    }


def status() -> dict[str, Any]:
    return {"matching": matching(), "ocr": ocr()}


def download(target: Path | None = None) -> Path:
    """Fetch the embedding model once into MODELS_DIR (needs internet and the forensics extra)."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:  # pragma: no cover - depends on the extra
        raise RuntimeError(
            'sentence-transformers is not installed: pip install -e ".[forensics]"'
        ) from exc
    dest = target or model_dir()
    dest.parent.mkdir(parents=True, exist_ok=True)
    SentenceTransformer(MODEL_REPO, device="cpu").save(str(dest))
    return dest
