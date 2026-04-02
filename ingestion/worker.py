# ingestion/worker.py

"""
Worker dispatcher: The central hub for file processing.

- Preprocesses embedded images in PDFs
- Dispatches to loaders based on file extension
- Saves parsed text into parsed_output/
- Audio processing unified with API logic
- Accepts user_id for user-aware processing
"""

import warnings
import logging
from pathlib import Path
from typing import Dict, Any, Optional

import cv2
import fitz  # PyMuPDF
import numpy as np

# -------------------------------------------------
# Silence noisy logs
# -------------------------------------------------

warnings.filterwarnings("ignore")
logging.getLogger("boto3").setLevel(logging.CRITICAL)
logging.getLogger("botocore").setLevel(logging.CRITICAL)
logging.getLogger("urllib3").setLevel(logging.CRITICAL)

logger = logging.getLogger(__name__)

# -------------------------------------------------
# Config
# -------------------------------------------------

DESKEW_ANGLE_THRESHOLD = 1
DENOISE_STRENGTH = 10
AUDIO_EXTENSIONS = [".mp3", ".wav", ".m4a", ".flac", ".ogg"]

# -------------------------------------------------
# Paths
# -------------------------------------------------

THIS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = THIS_DIR.parent

SAMPLE_DATA_DIR = PROJECT_ROOT / "ingestion" / "sample_data"
PARSED_OUTPUT_DIR = PROJECT_ROOT / "ingestion" / "parsed_output"
PROCESSED_IMAGES_DIR = PROJECT_ROOT / "ingestion" / "processed_images_output"
AUDIO_OUTPUT_DIR = PROJECT_ROOT / "speech" / "extracted_audios"

for d in [SAMPLE_DATA_DIR, PARSED_OUTPUT_DIR, PROCESSED_IMAGES_DIR, AUDIO_OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# -------------------------------------------------
# Loader imports
# -------------------------------------------------

try:
    from ingestion.pdf_loader import extract_from_pdf_any
except Exception:
    extract_from_pdf_any = None

try:
    from ingestion.docx_loader import extract_from_doc_any
except Exception:
    extract_from_doc_any = None

try:
    from ingestion.excel_loader import extract_from_excel_any
except Exception:
    extract_from_excel_any = None

try:
    from ingestion.ppt_loader import extract_from_ppt_any
except Exception:
    extract_from_ppt_any = None

try:
    from speech.stt_wrapper import transcribe_audio_groq
    from speech.transcript_integration import process_transcript
except Exception:
    transcribe_audio_groq = None
    process_transcript = None

# -------------------------------------------------
# Image preprocessing helpers
# -------------------------------------------------

def denoise_image(img: np.ndarray) -> np.ndarray:
    try:
        if img is None:
            return img
        if img.ndim == 2:
            return cv2.fastNlMeansDenoising(img, None, DENOISE_STRENGTH, 7, 21)
        if img.shape[2] == 3:
            return cv2.fastNlMeansDenoisingColored(
                img, None, DENOISE_STRENGTH, DENOISE_STRENGTH, 7, 21
            )
        return img
    except Exception:
        return img


def deskew_image(img: np.ndarray) -> np.ndarray:
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
        coords = np.column_stack(np.where(thresh > 0))
        if coords.size == 0:
            return img

        angle = cv2.minAreaRect(coords)[-1]
        angle = -(90 + angle) if angle < -45 else -angle

        if abs(angle) > DESKEW_ANGLE_THRESHOLD:
            (h, w) = img.shape[:2]
            M = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
            img = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)

        return img
    except Exception:
        return img


def preprocess_image_bytes(image_bytes: bytes) -> bytes:
    try:
        arr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return image_bytes
        img = deskew_image(denoise_image(img))
        ok, buf = cv2.imencode(".png", img)
        return buf.tobytes() if ok else image_bytes
    except Exception:
        return image_bytes


def pdf_stream_and_preprocess(pdf_path: str):
    doc = fitz.open(pdf_path)
    out_dir = PROCESSED_IMAGES_DIR / Path(pdf_path).stem
    out_dir.mkdir(parents=True, exist_ok=True)

    for i in range(len(doc)):
        page = doc.load_page(i)
        images = page.get_images(full=True)
        for idx, info in enumerate(images):
            xref = info[0]
            img = doc.extract_image(xref)
            if not img or "image" not in img:
                continue
            processed = preprocess_image_bytes(img["image"])
            with open(out_dir / f"page{i+1}_img{idx+1}.png", "wb") as f:
                f.write(processed)
    doc.close()

# -------------------------------------------------
# Save helper
# -------------------------------------------------

def save_parsed_text(base: str, content: Optional[str]) -> Optional[str]:
    try:
        out = PARSED_OUTPUT_DIR / f"{base}_extracted.txt"
        with open(out, "w", encoding="utf-8") as f:
            f.write(content or "")
        return str(out)
    except Exception:
        return None

# -------------------------------------------------
# Audio worker
# -------------------------------------------------

def run_audio_worker(file_path: str) -> Dict[str, Any]:
    if not callable(transcribe_audio_groq):
        return {"status": "error", "message": "STT unavailable"}

    text = transcribe_audio_groq(file_path)
    if not text:
        return {"status": "error", "message": "Empty transcription"}

    if callable(process_transcript):
        saved = process_transcript(text, file_path, str(AUDIO_OUTPUT_DIR))
        return {"status": "completed", "saved_to": saved}

    return {
        "status": "completed",
        "saved_to": save_parsed_text(Path(file_path).stem, text),
    }

# -------------------------------------------------
# MAIN ENTRYPOINT
# -------------------------------------------------

def run_worker(file_path: str, user_id: Optional[str] = None) -> dict:
    """
    Main worker entrypoint.
    user_id is optional (passed from API for user-aware processing).
    """
    path = Path(file_path)

    logger.info(f"WORKER_START | user={user_id} file={path.name}")

    if not path.exists():
        return {"status": "error", "message": "file not found"}

    ext = path.suffix.lower()
    base = path.stem

    # AUDIO
    if ext in AUDIO_EXTENSIONS:
        return run_audio_worker(file_path)

    # PDF
    if ext == ".pdf" and extract_from_pdf_any:
        pdf_stream_and_preprocess(file_path)
        out = extract_from_pdf_any(file_path)
        saved = save_parsed_text(base, out.get("text", ""))
        return {"status": "completed", "saved_to": saved}

    # HTML
    if ext in [".html", ".htm"] and extract_from_pdf_any:
        out = extract_from_pdf_any(file_path)
        saved = save_parsed_text(base, out.get("text", ""))
        return {"status": "completed", "saved_to": saved}

    # DOC
    if ext in [".docx", ".doc", ".odt", ".rtf", ".txt"] and extract_from_doc_any:
        out = extract_from_doc_any(file_path)
        saved = save_parsed_text(base, out.get("text", ""))
        return {"status": "completed", "saved_to": saved}

    # EXCEL
    if ext in [".xlsx", ".xls", ".csv"] and extract_from_excel_any:
        out = extract_from_excel_any(file_path)
        saved = save_parsed_text(base, out.get("text", ""))
        return {"status": "completed", "saved_to": saved}

    # PPT
    if ext in [".pptx", ".ppt"] and extract_from_ppt_any:
        out = extract_from_ppt_any(file_path)
        saved = save_parsed_text(base, out.get("text", ""))
        return {"status": "completed", "saved_to": saved}

    return {"status": "skipped", "message": f"unsupported ext {ext}"}
