# import pytesseract
# from PIL import Image
# import io
# from pdf2image import convert_from_bytes

# # If tesseract is NOT in PATH, uncomment and set path
# # pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# def extract_text_from_image(file_bytes: bytes) -> str:
#     """
#     Extract text from image or PDF bytes using Tesseract OCR
#     """

#     text_output = ""

#     try:
#         # Try PDF first
#         images = convert_from_bytes(file_bytes)
#         for img in images:
#             text_output += pytesseract.image_to_string(img)

#     except Exception:
#         # Not a PDF → treat as image
#         image = Image.open(io.BytesIO(file_bytes))
#         text_output = pytesseract.image_to_string(image)

#     return text_output.strip()
#new code
import io
import cv2
import numpy as np
from PIL import Image
import pytesseract
from pdf2image import convert_from_bytes


def _preprocess_image(pil_image: Image.Image) -> np.ndarray:
    """
    High-accuracy, low-cost OCR preprocessing
    """
    img = np.array(pil_image.convert("RGB"))

    # 1️⃣ Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 2️⃣ Remove noise
    gray = cv2.bilateralFilter(gray, 9, 75, 75)

    # 3️⃣ Improve contrast
    gray = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        2
    )

    return gray


def _ocr_image(image_np: np.ndarray) -> str:
    """
    Tesseract tuned for documents
    """
    config = (
        "--oem 3 "
        "--psm 6 "
        "-c preserve_interword_spaces=1"
    )

    text = pytesseract.image_to_string(image_np, config=config)
    return text.strip()


# def extract_text_from_image(file_bytes: bytes) -> str:
#     """
#     Universal OCR:
#     - Images
#     - PDFs (single & multi-page)
#     """

#     try:
#         # ---------- PDF ----------
#         if file_bytes[:4] == b"%PDF":
#             images = convert_from_bytes(file_bytes, dpi=300)
#             full_text = []

#             for page in images:
#                 processed = _preprocess_image(page)
#                 text = _ocr_image(processed)
#                 if text:
#                     full_text.append(text)

#             return "\n".join(full_text)

#         # ---------- IMAGE ----------
#         image = Image.open(io.BytesIO(file_bytes))
#         processed = _preprocess_image(image)
#         return _ocr_image(processed)

#     except Exception as e:
#         # 🔒 NEVER crash upload
#         print("OCR ERROR:", e)
#         return ""

import pytesseract
import cv2
import numpy as np

def extract_text_from_image(file_bytes: bytes) -> str:
    image = cv2.imdecode(np.frombuffer(file_bytes, np.uint8), cv2.IMREAD_COLOR)

    if image is None:
        return ""

    # --- Preprocessing (SAFE & FAST) ---
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    gray = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 31, 2
    )

    # 🔥 MULTI-LANGUAGE OCR (THIS IS THE FIX)
    text = pytesseract.image_to_string(
        gray,
        lang="eng+hin",
        config="--oem 3 --psm 6"
    )

    return text.strip()
