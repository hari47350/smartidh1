#ingestion/ppt_loader.py

import os
import io
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from PIL import Image
import pytesseract

try:
    import comtypes.client
except ImportError:
    comtypes = None


# If you have Tesseract installed in a custom path, set it here:
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def extract_text_from_shape(shape) -> str:
    """
    Recursively extract text from a shape or group of shapes.
    Handles plain text, grouped shapes, and tables.
    """
    text = ""

    # Groups: recurse into child shapes
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for s in shape.shapes:
            text += extract_text_from_shape(s)

    # Tables
    elif shape.shape_type == MSO_SHAPE_TYPE.TABLE:
        for row in shape.table.rows:
            row_text = "\t".join(cell.text.strip() for cell in row.cells)
            if row_text.strip():
                text += row_text + "\n"

    # Normal text frames
    elif getattr(shape, "has_text_frame", False):
        t = shape.text.strip()
        if t:
            text += t + "\n"

    return text


def ocr_images_in_slide(slide) -> str:
    """
    OCR all picture shapes in a slide and return text snippets.
    Images are NOT saved to disk – only text is returned.
    """
    ocr_parts = []

    for shape in slide.shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            try:
                img_blob = shape.image.blob
                img = Image.open(io.BytesIO(img_blob))
                ocr_text = pytesseract.image_to_string(img, lang="eng").strip()
                if ocr_text:
                    ocr_parts.append(f"\n[Image OCR]\n{ocr_text}\n")
            except Exception as e:
                print(f"⚠ OCR failed for picture on slide: {e}")

    return "".join(ocr_parts)


def extract_from_pptx(file_path: str, output_dir: str = "output") -> dict:
    """
    Extract text, table content and image OCR text from a .pptx file.

    Returns:
        {
            "text": "<full text>",
            "images": []
        }
    """
    file_path = str(file_path)
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"PPTX file not found: {file_path}")

    prs = Presentation(file_path)
    extracted_text = []

    for idx, slide in enumerate(prs.slides, start=1):
        extracted_text.append(f"\n--- Slide {idx} ---\n")

        # Shapes (text + tables)
        for shape in slide.shapes:
            extracted_text.append(extract_text_from_shape(shape))

        # Notes (if present)
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
                notes = slide.notes_slide.notes_text_frame.text
                if notes and notes.strip():
                    extracted_text.append(f"Notes:\n{notes.strip()}\n")
        except Exception:
            pass

        # OCR any picture shapes
        ocr_text = ocr_images_in_slide(slide)
        if ocr_text:
            extracted_text.append(ocr_text)

    full_text = "".join(extracted_text).strip()
    return {"text": full_text, "images": []}


def extract_from_ppt(file_path: str, output_dir: str = "output") -> dict:
    """
    Legacy .ppt support.

    To avoid fragile COM automation in background threads, we
    *do not* actually open .ppt here. Instead we return a clear message.

    If you truly need .ppt, convert it to .pptx first.
    """
    file_path = str(file_path)
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"PPT file not found: {file_path}")

    msg = (
        "Legacy .ppt files are not supported by ppt_loader. "
        "Please open the presentation in PowerPoint and save it as .pptx, "
        "then re-upload."
    )
    print(f"⚠ {msg}")
    return {"text": msg, "images": [], "error": msg}


def extract_from_ppt_any(file_path: str, output_dir: str = "output") -> dict:
    """
    Detect file type (.pptx or .ppt) and extract accordingly.

    - .pptx -> extract_from_pptx (text + tables + image OCR)
    - .ppt  -> friendly error message + no COM usage
    """
    file_path = str(file_path)
    ext = Path(file_path).suffix.lower()

    try:
        if ext == ".pptx":
            return extract_from_pptx(file_path, output_dir)
        elif ext == ".ppt":
            return extract_from_ppt(file_path, output_dir)
        else:
            raise ValueError("Unsupported file format. Supported: .pptx, .ppt")
    except Exception as e:
        print(f"[ERROR] Failed to extract from {file_path}: {e}")
        return {"text": "", "images": [], "error": str(e)}


if __name__ == "__main__":
    # Simple manual test
    sample = "sample.pptx"
    if os.path.exists(sample):
        out = extract_from_ppt_any(sample)
        print("\n=== Extracted Text ===\n")
        print(out["text"])
    else:
        print(f"No sample file '{sample}' found.")
