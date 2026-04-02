import os
import re
import pdfplumber
import pytesseract
from spellchecker import SpellChecker
from PIL import Image, ImageFilter, ImageEnhance, ImageOps
import io

# ---------------------------
# CONFIGURE TESSERACT PATH
# ---------------------------
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------------------------
# CONFIGURATION
# ---------------------------
pdf_path = r"C:\Users\admin\Downloads\Funtinoal Requirements SAP.pdf"
txt_path = "task_adaptive_output_with_stamps1.txt"
MIN_CHARS_PER_PAGE = 50
SPELLCHECK_THRESHOLD = 0.25
CUSTOM_DICTIONARY_FILE = "custom_terms.txt"  # optional: domain-specific words

# ---------------------------
# UTILITY FUNCTIONS
# ---------------------------

def preprocess_image(image, scanned=False):
    """Enhance image quality before OCR."""
    image = image.convert("L")  # grayscale
    image = image.filter(ImageFilter.MedianFilter())
    image = ImageEnhance.Contrast(image).enhance(2)
    image = image.filter(ImageFilter.SHARPEN)
    if scanned:  # extra preprocessing for scanned pages
        image = ImageOps.invert(image)
        image = image.point(lambda x: 0 if x < 140 else 255, '1')
    return image

def load_spellchecker():
    """Initialize spellchecker with domain-specific words."""
    spell = SpellChecker()
    domain_words = [
        "SAP", "ERP", "HANA", "S4HANA", "K-RIDE", "RFP", "BOQ", "IRCON", "KRCL",
        "tender", "bidder", "Nos", "Qty", "km", "mm", "kVA", "pdf", "doc", "Annexure"
    ]
    if os.path.exists(CUSTOM_DICTIONARY_FILE):
        with open(CUSTOM_DICTIONARY_FILE, 'r', encoding='utf-8') as f:
            domain_words += [line.strip() for line in f.readlines()]
    spell.word_frequency.load_words(domain_words)
    return spell

def validate_text(text, spell):
    """Validate extracted text for obvious errors."""
    cleaned = text.replace("\n", "").replace(" ", "")
    if len(cleaned) < MIN_CHARS_PER_PAGE:
        return False, "Text too short"

    words = re.findall(r"\b\w+\b", text)
    misspelled = spell.unknown(words)
    ratio = len(misspelled) / len(words) if words else 0

    if words and ratio > SPELLCHECK_THRESHOLD and ratio > 0.5:
        return False, f"Too many misspelled words: {len(misspelled)}"

    garbled_pattern = r"[^\w\s.,:;()\-\'\"%&/]"
    if re.search(garbled_pattern, text) and len(cleaned) < 100:
        return False, "Detected garbled characters"

    return True, "Text OK"

def ocr_with_best_mode(image):
    """Try multiple OCR modes and return the best result."""
    for psm in [6, 4, 3]:
        text = pytesseract.image_to_string(image, config=f"--oem 3 --psm {psm} -l eng")
        if len(text.strip()) >= MIN_CHARS_PER_PAGE:
            return text
    return pytesseract.image_to_string(image, config="--oem 3 -l eng")

def clean_extracted_text(raw_text):
    """Clean OCR/text extraction noise for readability."""
    cleaned = raw_text
    cleaned = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", cleaned)
    cleaned = re.sub(r"\n{2,}", "\n\n", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"([.,;:])([A-Za-z])", r"\1 \2", cleaned)
    cleaned = re.sub(r"[^\x00-\x7F]+", " ", cleaned)
    cleaned = "\n".join(line.strip() for line in cleaned.splitlines())
    return cleaned.strip()

# ---------------------------
# MAIN EXTRACTION
# ---------------------------
text_output = ""
document_has_issues = False
issue_messages = []

total_pages = 0
clean_pages = 0
total_words = 0
correct_words = 0

spell = load_spellchecker()

try:
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for page_num, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            valid, msg = validate_text(page_text, spell)

            # If page text is clean
            if len(page_text.strip()) >= MIN_CHARS_PER_PAGE and valid:
                clean_pages += 1
                text_output += f"\n--- Page {page_num} ---\n{page_text.strip()}\n"
            else:
                document_has_issues = True
                issue_messages.append(f"Page {page_num}: {msg} (using OCR fallback)")

            # Always try to extract **stamp/image text**
            image = page.to_image(resolution=600).original
            image = preprocess_image(image, scanned=True)
            text_from_stamp = ocr_with_best_mode(image)

            # Merge OCR stamp text only if it's non-trivial
            if len(text_from_stamp.strip()) >= MIN_CHARS_PER_PAGE:
                text_output += f"\n--- Page {page_num} (Stamp/OCR) ---\n{text_from_stamp.strip()}\n"

            # Update word-level accuracy
            words = re.findall(r"\b\w+\b", page_text + " " + text_from_stamp)
            total_words += len(words)
            correct_words += len(words) - len(spell.unknown(words))

except Exception as e:
    document_has_issues = True
    issue_messages.append(f"Document processing failed: {str(e)}")

# ---------------------------
# CLEAN & SAVE OUTPUT
# ---------------------------
final_cleaned_text = clean_extracted_text(text_output)

txt_folder = os.path.dirname(os.path.abspath(txt_path))
if txt_folder and not os.path.exists(txt_folder):
    os.makedirs(txt_folder, exist_ok=True)

try:
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(final_cleaned_text)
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
print(f"📁 Cleaned output saved to: {txt_path}")
