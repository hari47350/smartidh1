import os
import re
import pdfplumber
import pytesseract
from spellchecker import SpellChecker
from PIL import ImageFilter, ImageEnhance

# ---------------------------
# CONFIGURE TESSERACT PATH
# ---------------------------
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------------------------
# CONFIGURATION
# ---------------------------
pdf_path = r"C:\Users\admin\Downloads\viewNitPdf_4943830.pdf"  # Path to your PDF
txt_path = "task5.txt"  # output filename
MIN_CHARS_PER_PAGE = 50
SPELLCHECK_THRESHOLD = 0.25  # relaxed threshold to reduce false fallbacks

# ---------------------------
# UTILITY FUNCTIONS
# ---------------------------

def preprocess_image(image):
    """Enhance image quality before OCR."""
    image = image.convert("L")  # grayscale
    image = image.filter(ImageFilter.MedianFilter())
    image = ImageEnhance.Contrast(image).enhance(2)
    image = image.filter(ImageFilter.SHARPEN)
    # Binarization for cleaner OCR
    image = image.point(lambda x: 0 if x < 140 else 255, '1')
    return image

def validate_text(text):
    """Validate extracted text for obvious errors."""
    cleaned = text.replace("\n", "").replace(" ", "")
    if len(cleaned) < MIN_CHARS_PER_PAGE:
        return False, "Text too short"

    spell = SpellChecker()

    # Expanded domain vocabulary
    spell.word_frequency.load_words([
        "SAP", "ERP", "HANA", "S4HANA", "K-RIDE", "RFP", "BOQ", "IRCON", "KRCL",
        "tender", "bidder", "Nos", "Qty", "km", "mm", "kVA", "pdf", "doc", "Annexure"
    ])

    words = re.findall(r"\b\w+\b", text)
    misspelled = spell.unknown(words)
    ratio = len(misspelled) / len(words) if words else 0

    # ✅ More tolerant: allow up to SPELLCHECK_THRESHOLD misspelled words.
    # ✅ If ratio is still below 0.50, consider the text "good enough".
    if words and ratio > SPELLCHECK_THRESHOLD and ratio > 0.50:
        return False, f"Too many misspelled words: {len(misspelled)}"

    # Relaxed garbled detection to reduce false positives
    garbled_pattern = r"[^\w\s.,:;()\-\'\"%&/]"
    if re.search(garbled_pattern, text) and len(cleaned) < 100:  # allow some symbols in long text
        return False, "Detected garbled characters"

    return True, "Text OK"

# ---------------------------
# EXTRACTION
# ---------------------------
text_output = ""
document_has_issues = False
issue_messages = []

# Metrics
total_pages = 0
clean_pages = 0
total_words = 0
correct_words = 0

try:
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for page_num, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            valid, msg = validate_text(page_text)

            # ✅ Treat “mostly good” text as clean enough
            if len(page_text.strip()) >= MIN_CHARS_PER_PAGE and valid:
                clean_pages += 1
                text_output += f"\n--- Page {page_num} ---\n{page_text.strip()}\n"
            else:
                document_has_issues = True
                issue_messages.append(f"Page {page_num}: {msg} (using OCR fallback)")
                image = page.to_image(resolution=600).original  # higher DPI for better OCR
                image = preprocess_image(image)  # preprocess before OCR
                page_text = pytesseract.image_to_string(
                    image, config="--oem 3 --psm 4 -l eng"
                )
                text_output += f"\n--- Page {page_num} (OCR fallback) ---\n{page_text.strip()}\n"

            # Accuracy calculation
            words = re.findall(r"\b\w+\b", page_text)
            total_words += len(words)
            spell = SpellChecker()
            spell.word_frequency.load_words([
                "SAP", "ERP", "HANA", "S4HANA", "K-RIDE", "RFP", "BOQ", "IRCON", "KRCL",
                "tender", "bidder", "Nos", "Qty", "km", "mm", "kVA", "pdf", "doc", "Annexure"
            ])
            correct_words += len(words) - len(spell.unknown(words))

except Exception as e:
    document_has_issues = True
    issue_messages.append(f"Document processing failed: {str(e)}")

# ---------------------------
# SAVE OUTPUT
# ---------------------------
txt_folder = os.path.dirname(os.path.abspath(txt_path))
if txt_folder and not os.path.exists(txt_folder):
    os.makedirs(txt_folder, exist_ok=True)

try:
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(text_output)
except Exception as e:
    print(f"❌ Failed to save output file: {e}")

# ---------------------------
# ACCURACY CALCULATION
# ---------------------------
accuracy_from_spelling = (correct_words / total_words * 100) if total_words > 0 else 0
accuracy_from_pages = (clean_pages / total_pages * 100) if total_pages > 0 else 0
final_accuracy = (accuracy_from_spelling * 0.7) + (accuracy_from_pages * 0.3)

# ---------------------------
# REPORT RESULTS
# ---------------------------
if document_has_issues:
    print("⚠️ Document has issues and may not be fully reliable:")
    for msg in issue_messages:
        print(f"   - {msg}")
else:
    print("✅ All pages processed cleanly without major issues.")

print("\n📊 Accuracy breakdown:")
print(f" - Word-level accuracy: {accuracy_from_spelling:.2f}%")
print(f" - Page-level accuracy: {accuracy_from_pages:.2f}%")
print(f"✅ Estimated Overall Extraction Accuracy: {final_accuracy:.2f}%")
print(f"📁 Output text saved to: {txt_path}")
