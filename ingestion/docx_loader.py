#ingestion/docx_loader.py

import os
import re
import io
from pathlib import Path

import pypandoc
from docx import Document
from PIL import Image
import pytesseract

# -------------------------------
# Optional SpellChecker support
# -------------------------------
try:
    from spellchecker import SpellChecker as _BaseSpellChecker

    class _SafeSpellChecker(_BaseSpellChecker):
        """SpellChecker wrapper so tests can monkeypatch this global instance."""
        pass

    spell = _SafeSpellChecker()
except Exception:
    class _DummySpellChecker:
        def unknown(self, words):
            return set()

        def correction(self, word):
            return word

    spell = _DummySpellChecker()

# --- CONFIGURATION (project-root aware) ---

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
INPUT_FOLDER = PROJECT_ROOT / "ingestion" / "sample_data"
OUTPUT_FOLDER = PROJECT_ROOT / "ingestion" / "parsed_output"

OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

# Path to tesseract (update if needed)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# =========================
# Shared spell helper
# =========================

def correct_text_spelling(text: str) -> str:
    """
    Run spell checking over the extracted text.
    """
    if not text or not text.strip():
        return text

    corrected_lines = []

    for line in text.splitlines():
        if not line.strip():
            corrected_lines.append(line)
            continue

        # Words or single punctuation tokens
        tokens = re.findall(r"\w+|[^\w\s]", line, re.UNICODE)
        word_tokens = [t for t in tokens if t.isalpha()]

        try:
            misspelled = spell.unknown(word_tokens)
        except Exception:
            corrected_lines.append(line)
            continue

        new_tokens = []
        for tok in tokens:
            if tok.isalpha() and tok in misspelled:
                try:
                    corr = spell.correction(tok)
                    new_tokens.append(corr or tok)
                except Exception:
                    new_tokens.append(tok)
            else:
                new_tokens.append(tok)

        rebuilt = ""
        for i, tok in enumerate(new_tokens):
            if i == 0:
                rebuilt += tok
            else:
                if re.match(r"[.,!?;:]", tok):
                    rebuilt += tok
                else:
                    rebuilt += " " + tok

        corrected_lines.append(rebuilt)

    return "\n".join(corrected_lines)


# =========================
# DOCX image OCR
# =========================

def extract_images_from_docx(docx_path: str) -> str:
    """Extract all images from DOCX in-memory and OCR them (text only)."""
    ocr_text = ""
    doc = Document(docx_path)

    for rel in doc.part.rels.values():
        if "image" in rel.target_ref:
            try:
                image_data = rel.target_part.blob
                img = Image.open(io.BytesIO(image_data))
                text = pytesseract.image_to_string(img, lang="eng")
                if text.strip():
                    ocr_text += "\n--- OCR Extracted from Image ---\n" + text.strip() + "\n"
            except Exception as e:
                print(f"⚠ OCR failed for image: {e}")

    return ocr_text


# =========================
# Core processing
# =========================

def process_file(file_path: str):
    """
    CLI-style function:
    - Reads docx/doc/odt/rtf/txt
    - OCRs images (for docx)
    - Spell-corrects text
    - Saves to OUTPUT_FOLDER/<base>_extracted.txt
    """
    filename = os.path.basename(file_path)
    file_ext = os.path.splitext(filename)[1].lower()
    raw_text = ""

    print(f"📄 Processing {filename} ...")

    try:
        if file_ext in [".docx", ".doc", ".odt", ".rtf"]:
            raw_text = pypandoc.convert_file(file_path, "plain", extra_args=["--wrap=none"])
            if file_ext == ".docx":
                raw_text += extract_images_from_docx(file_path)

        elif file_ext == ".txt":
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                raw_text = f.read()

        else:
            print(f"🟡 Skipping unsupported file type: {filename}")
            return

        corrected_text = correct_text_spelling(raw_text)

        os.makedirs(OUTPUT_FOLDER, exist_ok=True)
        base_name, _ = os.path.splitext(filename)
        output_file = OUTPUT_FOLDER / f"{base_name}_extracted.txt"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(f"--- Extracted from {filename} ---\n\n{corrected_text}")

        print(f"✅ Saved: {output_file}")

    except Exception as e:
        print(f"❌ Failed while processing {filename}: {e}")


def process_all_files(input_folder: Path = INPUT_FOLDER):
    supported_extensions = [".docx", ".doc", ".odt", ".rtf", ".txt"]
    file_count = 0
    for filename in os.listdir(input_folder):
        if any(filename.lower().endswith(ext) for ext in supported_extensions):
            process_file(str(input_folder / filename))
            file_count += 1
    print(f"\n🎉 All {file_count} documents processed successfully!")


# =========================
# Worker-facing API
# =========================

def extract_from_doc_any(file_path: str) -> dict:
    """
    Used by worker.py:
      - Reads a single docx/doc/odt/rtf/txt
      - OCR for images if .docx
      - Spell-correct the full text
      - Returns dict with 'text'
    """
    filename = os.path.basename(file_path)
    file_ext = os.path.splitext(filename)[1].lower()
    raw_text = ""

    if not os.path.exists(file_path):
        return {"text": "", "error": f"File not found: {file_path}"}

    try:
        if file_ext in [".docx", ".doc", ".odt", ".rtf"]:
            raw_text = pypandoc.convert_file(file_path, "plain", extra_args=["--wrap=none"])
            if file_ext == ".docx":
                raw_text += extract_images_from_docx(file_path)

        elif file_ext == ".txt":
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                raw_text = f.read()
        else:
            return {"text": "", "error": f"Unsupported document extension: {file_ext}"}

        corrected = correct_text_spelling(raw_text)
        return {"text": corrected}

    except Exception as e:
        print(f"❌ extract_from_doc_any error for {filename}: {e}")
        return {"text": "", "error": str(e)}


if __name__ == "__main__":
    process_all_files()
