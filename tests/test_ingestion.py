# tests/test_ingestion.py
import pytest
from ingestion.sample_docs.pdf_to_text import validate_text, preprocess_image
from PIL import Image

# ---------------------------
# PDF_TO_TEXT TESTS
# ---------------------------

def test_validate_text_valid():
    # Ensure the text is longer than MIN_CHARS_PER_PAGE
    text = (
        "This is a sample text containing SAP and HANA. "
        "We are adding extra words so it passes the minimum length requirement. "
        "Still more words to exceed fifty characters easily."
    )
    valid, msg = validate_text(text)
    assert valid is True
    assert msg == "Text OK"

def test_validate_text_short():
    text = "Hi"
    valid, msg = validate_text(text)
    assert valid is False
    assert msg == "Text too short"

def test_validate_text_garbled():
    text = (
        "This contains weird chars: @$#% &*() and enough text to exceed fifty chars."
    )
    valid, msg = validate_text(text)
    assert valid is False
    assert "Detected garbled characters" in msg

# ---------------------------
# PREPROCESS IMAGE TEST
# ---------------------------

def test_preprocess_image_creates_image():
    # Create a dummy image
    img = Image.new("RGB", (10, 10), color="white")
    processed = preprocess_image(img)
    assert isinstance(processed, Image.Image)
    # The processed image should not be None
    assert processed is not None
