"""Safe multimodal OCR extraction for Tamil and English images/PDFs.

Uses Tesseract (via pytesseract) when available in the runtime environment.
When the Tesseract system binary is not installed, reports status honestly
and extracts metadata / embedded text where present without fabricating OCR text.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any


def get_ocr_status() -> dict[str, Any]:
    tesseract_path = shutil.which("tesseract")
    pytesseract_installed = False
    try:
        import pytesseract  # noqa: F401
        pytesseract_installed = True
    except Exception:
        pytesseract_installed = False

    return {
        "engine": "tesseract" if (tesseract_path and pytesseract_installed) else "unavailable_fallback",
        "tesseract_binary_found": bool(tesseract_path),
        "pytesseract_installed": pytesseract_installed,
        "languages": ["eng", "tam"] if tesseract_path else [],
        "note": (
            "Tesseract OCR ready for Tamil and English."
            if (tesseract_path and pytesseract_installed)
            else "Tesseract binary or pytesseract not installed on this host; uploaded files are integrity-hashed and queued for manual/external OCR review."
        ),
    }


def extract_text_from_file(file_path: Path, mime_type: str = "") -> dict[str, Any]:
    """Extract text safely from an uploaded image, PDF, CSV, JSON, or TXT file."""
    suffix = file_path.suffix.lower()
    if suffix in (".txt", ".csv", ".json"):
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
            return {
                "extracted_text": text[:20000],
                "method": "direct_utf8_read",
                "ocr_used": False,
                "status": "ok",
            }
        except Exception as exc:
            return {"extracted_text": "", "method": "direct_utf8_read", "ocr_used": False, "status": "error", "error": str(exc)}

    if suffix in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"):
        status = get_ocr_status()
        if status["engine"] == "tesseract":
            try:
                import pytesseract
                from PIL import Image
                img = Image.open(file_path)
                text = pytesseract.image_to_string(img, lang="tam+eng")
                return {
                    "extracted_text": text.strip(),
                    "method": "tesseract_tam_eng",
                    "ocr_used": True,
                    "status": "ok",
                    "dimensions": list(img.size),
                }
            except Exception as exc:
                return {"extracted_text": "", "method": "tesseract_tam_eng", "ocr_used": True, "status": "error", "error": str(exc)}

        # Honest fallback when Tesseract isn't installed
        dims = None
        try:
            from PIL import Image
            with Image.open(file_path) as img:
                dims = list(img.size)
        except Exception:
            pass
        return {
            "extracted_text": "",
            "method": "ocr_engine_unavailable",
            "ocr_used": False,
            "status": "pending_manual_ocr",
            "dimensions": dims,
            "note": status["note"],
        }

    if suffix == ".pdf":
        # Lightweight stream text check without external heavy PDF binaries
        raw = file_path.read_bytes()
        ascii_chunks = raw.decode("latin-1", errors="ignore")
        # Extract simple parenthesized literal strings only if present
        import re
        literals = re.findall(r"\(([A-Za-z0-9\s.,:/₹\-_]{4,120})\)", ascii_chunks)
        extracted = " ".join(literals[:80]).strip()
        return {
            "extracted_text": extracted,
            "method": "pdf_literal_text_extract" if extracted else "pdf_requires_ocr",
            "ocr_used": False,
            "status": "ok" if extracted else "pending_manual_ocr",
            "note": "Basic PDF text extracted." if extracted else "Scanned PDF detected; install Tesseract for Tamil+English OCR.",
        }

    return {
        "extracted_text": "",
        "method": "unsupported",
        "ocr_used": False,
        "status": "unsupported",
    }
