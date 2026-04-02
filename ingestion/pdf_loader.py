# ingestion/pdf_loader.py

"""
Fast PDF / HTML extractor with OCR + tables + spell correction.
"""

import os
import re
import io
from pathlib import Path
from typing import Optional

import fitz
import pytesseract
import pdfplumber
from PIL import Image
import cv2
import numpy as np
from bs4 import BeautifulSoup
from spellchecker import SpellChecker

# -------------------------------------------------
# Paths
# -------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_IMAGES_ROOT = PROJECT_ROOT / "ingestion" / "processed_images_output"

# Update this path if Tesseract is installed elsewhere
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

USE_OCR_FALLBACK = True
ENABLE_EMBEDDED_IMAGE_OCR = True
OCR_DPI = 200

spell = SpellChecker(language="en")

# -------------------------------------------------
# Helpers
# -------------------------------------------------
def is_text_reliable(text: str) -> bool:
    if not text or len(text.strip()) < 100:
        return False
    junk = re.sub(r'[\s\w.,;!?@#$%^&*()\-_=+:/\\\'"]', '', text)
    return (len(junk) / len(text)) <= 0.05


def correct_text_spelling(text: str) -> str:
    words = text.split()
    misspelled = spell.unknown(w.lower() for w in words if w.isalpha())
    fixed = []
    for w in words:
        lw = w.lower()
        if lw in misspelled:
            c = spell.correction(lw) or lw
            fixed.append(c.capitalize() if w.istitle() else c)
        else:
            fixed.append(w)
    return " ".join(fixed)


def extract_structured_tables(pdf_path: str, page_index: int) -> str:
    out = ""
    with pdfplumber.open(pdf_path) as pdf:
        if page_index >= len(pdf.pages):
            return ""
        tables = pdf.pages[page_index].extract_tables()
        for t in tables or []:
            for row in t:
                out += " | ".join(cell or "" for cell in row) + "\n"
    return out.strip()


def _find_preprocessed_image(stem: str, page: int, idx: int) -> Optional[Path]:
    folder = PROCESSED_IMAGES_ROOT / stem
    if not folder.exists():
        return None
    for f in folder.iterdir():
        if f.name.startswith(f"page{page}_img{idx}"):
            return f
    return None


def ocr_embedded_images(doc, page_idx: int, stem: str) -> str:
    page = doc.load_page(page_idx)
    images = page.get_images(full=True)
    text = ""
    for i, info in enumerate(images):
        img_path = _find_preprocessed_image(stem, page_idx + 1, i + 1)
        if img_path and img_path.exists():
            img = Image.open(img_path)
        else:
            img_bytes = doc.extract_image(info[0]).get("image")
            img = Image.open(io.BytesIO(img_bytes))
        txt = pytesseract.image_to_string(img).strip()
        if txt:
            text += f"\n--- OCR image {i+1} ---\n{correct_text_spelling(txt)}\n"
    return text


def ocr_page_with_pymupdf(page) -> str:
    try:
        tp = page.get_textpage_ocr(dpi=OCR_DPI, full=True)
        return page.get_text(textpage=tp)
    except Exception:
        return ""

# -------------------------------------------------
# HTML
# -------------------------------------------------
def extract_html_content(path: str) -> str:
    soup = BeautifulSoup(open(path, encoding="utf-8"), "html.parser")
    return correct_text_spelling(soup.get_text("\n", strip=True))

# -------------------------------------------------
# PUBLIC API
# -------------------------------------------------
def extract_from_pdf_any(file_path: str) -> dict:
    ext = Path(file_path).suffix.lower()

    if ext in [".html", ".htm"]:
        return {"text": extract_html_content(file_path)}

    if ext != ".pdf":
        return {"text": "", "error": "unsupported type"}

    doc = fitz.open(file_path)
    stem = Path(file_path).stem
    text = ""

    for i in range(len(doc)):
        page = doc.load_page(i)
        digital = page.get_text("text") or ""

        if USE_OCR_FALLBACK and not is_text_reliable(digital):
            digital = ocr_page_with_pymupdf(page) or digital

        page_text = correct_text_spelling(digital)
        tables = extract_structured_tables(file_path, i)
        images = ocr_embedded_images(doc, i, stem) if ENABLE_EMBEDDED_IMAGE_OCR else ""

        text += f"\n--- Page {i+1} ---\n{page_text}\n{tables}\n{images}"

    doc.close()
    return {"text": text.strip()}
