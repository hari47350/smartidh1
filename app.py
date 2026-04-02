from fastapi import FastAPI
from llm.classify import classify_document
from llm.extract import extract_fields
from config.document_fields import DOCUMENT_FIELDS

app = FastAPI()

@app.post("/process-document")
def process_document(payload: dict):
    text = payload.get("text", "")

    if not text:
        return {"error": "Empty document"}

    doc_type = classify_document(text)

    if doc_type not in DOCUMENT_FIELDS:
        return {
            "document_type": "unknown",
            "reason": "unsupported_document"
        }

    extracted = extract_fields(
        text,
        doc_type,
        DOCUMENT_FIELDS[doc_type]
    )

    return {
        "document_type": doc_type,
        "extracted_fields": extracted
    }
