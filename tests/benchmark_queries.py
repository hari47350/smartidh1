"""
Post-Migration Benchmarking Script for parsed_segments Collection.

This script:
1. Ensures at least one parsed segment exists for a given tenant/document.
2. Measures query performance for that tenant/document.
3. Displays execution time and explain plan, including index usage.

Author: Your Name
Date: YYYY-MM-DD
"""

import time
from datetime import datetime, timezone
from storage.mongo_client import get_db

# -------------------------
# Step 0: Initialize MongoDB connection
# -------------------------
db = get_db()  # Retrieve database instance from custom mongo_client module

# -------------------------
# Step 1: Define tenant and document to benchmark
# -------------------------
TENANT_ID = "t1"  # Tenant ID to benchmark
DOC = db.raw_documents.find_one({"tenant_id": TENANT_ID})  # Fetch a document
if not DOC:
    raise Exception(f"No raw document found for tenant '{TENANT_ID}'.")

DOC_ID = str(DOC["_id"])  # Convert ObjectId to string to match schema

# -------------------------
# Step 2: Ensure at least one parsed segment exists
# -------------------------
segment_count = db.parsed_segments.count_documents({"tenant_id": TENANT_ID, "doc_id": DOC_ID})

if segment_count == 0:
    # Insert a sample parsed segment for benchmarking if none exists
    sample_segment = {
        "tenant_id": TENANT_ID,
        "doc_id": DOC_ID,
        "page_number": 1,
        "text": "Sample OCR segment for post-migration benchmarking.",
        "bbox": {"x": 0, "y": 0, "w": 100, "h": 50},
        "confidence": 0.99,
        "ocr_engine": "tesseract-5.0",
        "entities": ["sample_entity"],
        "created_at": datetime.now(timezone.utc)
    }
    db.parsed_segments.insert_one(sample_segment)
    print("Inserted sample parsed segment for benchmarking")

# -------------------------
# Step 3: Benchmark query
# -------------------------
query = {"tenant_id": TENANT_ID, "doc_id": DOC_ID}  # Query filter

start = time.time()  # Start timer
segments = list(db.parsed_segments.find(query))  # Execute query
elapsed_ms = (time.time() - start) * 1000        # Convert to milliseconds

print(f"Query returned {len(segments)} segments in {elapsed_ms:.2f} ms")

# -------------------------
# Step 4: Explain plan
# -------------------------
plan = db.parsed_segments.find(query).explain()  # Get explain plan for query
execution_time = plan["executionStats"]["executionTimeMillis"]  # Query execution time
winning_plan = plan["queryPlanner"]["winningPlan"]

# Extract index used, default to "N/A" if none
index_used = winning_plan.get("inputStage", {}).get("indexName", "N/A")

print(f"Explain Plan Execution Time: {execution_time} ms")
print(f"Index Used: {index_used}")

# -------------------------
# End of script
# -------------------------
