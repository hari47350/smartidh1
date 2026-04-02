"""
Stress Test Data Insertion Script for MongoDB.

This script inserts a specified number of parsed segments into the 
`parsed_segments` collection for benchmarking or stress testing purposes.

Author: Your Name
Date: YYYY-MM-DD
"""

from datetime import datetime, timezone
from bson import ObjectId
from storage.mongo_client import get_db

# -------------------------
# Step 0: Initialize MongoDB connection
# -------------------------
db = get_db()  # Retrieve database object from custom mongo_client module

# -------------------------
# Step 1: Fetch a valid document ID
# -------------------------
DOC = db.raw_documents.find_one()  # Fetch one document from raw_documents

if not DOC:
    # If no document exists, raise an exception
    raise Exception("No raw document found. Insert one first.")

DOC_ID = str(DOC["_id"])  # Convert ObjectId to string for consistent usage

# -------------------------
# Step 2: Define number of segments to insert
# -------------------------
NUM_SEGMENTS = 10000  # Adjust this number for stress testing

print(f"Inserting {NUM_SEGMENTS} parsed segments for stress test...")

# -------------------------
# Step 3: Insert parsed segments
# -------------------------
for i in range(NUM_SEGMENTS):
    db.parsed_segments.insert_one({
        "tenant_id": f"t{i % 5}",           # Cycle through 5 tenants for diversity
        "doc_id": DOC_ID,                    # Associate segment with fetched document
        "page_number": (i % 10) + 1,        # Cycle through pages 1-10
        "text": f"Sample text segment {i}", # Sample segment text
        "bbox": {"x": 0, "y": 0, "w": 100, "h": 50},  # Bounding box coordinates
        "confidence": 0.95,                 # OCR confidence score
        "ocr_engine": "tesseract",          # OCR engine used
        "entities": ["sample_entity"],      # Example entity list
        "created_at": datetime.now(timezone.utc)  # UTC timestamp of insertion
    })

# -------------------------
# Step 4: Completion message
# -------------------------
print("Stress test data insertion complete.")
