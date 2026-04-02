"""
Benchmarking script for MongoDB parsed_segments collection.

This script:
1. Optionally inserts stress test data for a given tenant/document.
2. Runs query benchmarks to measure performance.
3. Calculates average query time over multiple iterations.
4. Prints the explain plan and index used for the query.

Author: Your Name
Date: YYYY-MM-DD
"""

import time
from datetime import datetime, timezone
from bson import ObjectId
from storage.mongo_client import get_db

# -------------------------
# Step 0: Initialize MongoDB connection
# -------------------------
db = get_db()  # Get the database instance from custom mongo_client module

# -------------------------
# Step 1: Fetch a valid document ID for testing
# -------------------------
DOC = db.raw_documents.find_one()  # Fetch first document from raw_documents

if not DOC:
    # Stop script if no document is found
    raise Exception("No raw document found. Insert one first.")

DOC_ID = str(DOC["_id"])  # Convert ObjectId to string for consistency
TENANT_ID = "t0"          # Tenant ID to benchmark

# -------------------------
# Step 2: Stress test data insertion (optional)
# -------------------------
NUM_SEGMENTS = 10000  # Number of segments to insert

# Count existing segments to avoid duplicates
existing_count = db.parsed_segments.count_documents({
    "tenant_id": TENANT_ID,
    "doc_id": DOC_ID
})

if existing_count < NUM_SEGMENTS:
    print(f"Inserting {NUM_SEGMENTS - existing_count} parsed segments for stress test...")
    for i in range(NUM_SEGMENTS - existing_count):
        # Insert a single parsed segment
        db.parsed_segments.insert_one({
            "tenant_id": f"t{i % 5}",           # Cycle through 5 tenants
            "doc_id": DOC_ID,                    # Associate segment with document
            "page_number": (i % 10) + 1,        # Cycle through pages 1-10
            "text": f"Sample text segment {i}", # Example text
            "bbox": {"x": 0, "y": 0, "w": 100, "h": 50},  # Bounding box
            "confidence": 0.95,                 # OCR confidence score
            "ocr_engine": "tesseract",          # OCR engine used
            "entities": ["sample_entity"],      # Sample entities
            "created_at": datetime.now(timezone.utc)  # Timestamp
        })
    print("Stress test data insertion complete.")

# -------------------------
# Step 3: Benchmark queries
# -------------------------
ITERATIONS = 10  # Number of query iterations
times = []       # List to store execution time for each iteration

query = {"tenant_id": TENANT_ID, "doc_id": DOC_ID}  # Query filter

print("\nRunning benchmark queries...")
for i in range(ITERATIONS):
    start = time.time()                          # Start timer
    segments = list(db.parsed_segments.find(query))  # Execute query
    elapsed_ms = (time.time() - start) * 1000   # Convert to milliseconds
    times.append(elapsed_ms)
    print(f"Iteration {i+1}: Query returned {len(segments)} segments in {elapsed_ms:.2f} ms")

# Calculate and display average query time
avg_time = sum(times) / len(times)
print(f"\nAverage query time over {ITERATIONS} iterations: {avg_time:.2f} ms")

# -------------------------
# Step 4: Explain plan
# -------------------------
plan = db.parsed_segments.find(query).explain()  # Get query explain plan
execution_time = plan["executionStats"]["executionTimeMillis"]  # Execution time

# Extract index used; supports nested stages
winning_plan = plan["queryPlanner"]["winningPlan"]
index_used = (
    winning_plan.get("inputStage", {}).get("indexName")
    or winning_plan.get("inputStage", {}).get("inputStage", {}).get("indexName")
    or "N/A"
)

print(f"Explain Plan Execution Time: {execution_time} ms")
print(f"Index Used: {index_used}")

# -------------------------
# End of script
# -------------------------
