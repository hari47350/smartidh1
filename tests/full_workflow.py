"""
Benchmarking script for MongoDB parsed_segments collection.

This script:
1. Inserts stress test data (parsed segments) if needed.
2. Runs query benchmarks for a specific tenant and document.
3. Measures query performance across multiple iterations.
4. Displays the explain plan and index usage for the query.

Author: Your Name
Date: YYYY-MM-DD
"""

import time
from datetime import datetime, timezone
from storage.mongo_client import get_db

# -------------------------
# Step 0: Initialize MongoDB connection
# -------------------------
db = get_db()  # Retrieve the database object from custom mongo_client module

# -------------------------
# Step 1: Fetch a valid document ID for testing
# -------------------------
DOC = db.raw_documents.find_one()  # Get the first document from raw_documents collection

if not DOC:
    # If no document exists, stop the script and notify the user
    raise Exception("No raw document found. Insert one first.")

DOC_ID = str(DOC["_id"])  # Convert ObjectId to string for consistent usage
TENANT_ID = "t0"          # Tenant ID to use for benchmarking

# -------------------------
# Step 2: Stress test data insertion
# -------------------------
NUM_SEGMENTS = 20000  # Number of segments to insert for stress testing

# Count existing segments to avoid duplicate insertion
existing_count = db.parsed_segments.count_documents({
    "tenant_id": TENANT_ID,
    "doc_id": DOC_ID
})

if existing_count < NUM_SEGMENTS:
    print(f"Inserting {NUM_SEGMENTS - existing_count} parsed segments for stress test...")
    for i in range(NUM_SEGMENTS - existing_count):
        # Insert a single parsed segment document
        db.parsed_segments.insert_one({
            "tenant_id": f"t{i % 5}",          # Assign tenant in round-robin for multiple tenants
            "doc_id": DOC_ID,                   # Link segment to the chosen document
            "page_number": (i % 10) + 1,       # Page number cycling 1-10
            "text": f"Sample text segment {i}",# Sample segment text
            "bbox": {"x": 0, "y": 0, "w": 100, "h": 50},  # Bounding box coordinates
            "confidence": 0.95,                # OCR confidence
            "ocr_engine": "tesseract",         # OCR engine used
            "entities": ["sample_entity"],     # Example entity list
            "created_at": datetime.now(timezone.utc)  # Timestamp of creation
        })
    print("Stress test data insertion complete.")

# -------------------------
# Step 3: Benchmark queries
# -------------------------
ITERATIONS = 10          # Number of iterations to measure query performance
times = []               # List to store elapsed time for each iteration

query = {"tenant_id": TENANT_ID, "doc_id": DOC_ID}  # Query filter for tenant/document

print("\nRunning benchmark queries...")
for i in range(ITERATIONS):
    start = time.time()  # Start timer
    segments = list(db.parsed_segments.find(query))  # Execute query and convert cursor to list
    elapsed_ms = (time.time() - start) * 1000       # Calculate elapsed time in milliseconds
    times.append(elapsed_ms)
    print(f"Iteration {i+1}: Query returned {len(segments)} segments in {elapsed_ms:.2f} ms")

# Calculate average query time over all iterations
avg_time = sum(times) / len(times)
print(f"\nAverage query time over {ITERATIONS} iterations: {avg_time:.2f} ms")

# -------------------------
# Step 4: Explain plan for query
# -------------------------
plan = db.parsed_segments.find(query).explain()  # Get explain plan to analyze performance

execution_time = plan["executionStats"]["executionTimeMillis"]  # Time in ms for query execution
winning_plan = plan["queryPlanner"]["winningPlan"]               # Plan MongoDB used to execute query
index_used = winning_plan.get("inputStage", {}).get("indexName", "N/A")  # Index used, if any

print(f"Explain Plan Execution Time: {execution_time} ms")
print(f"Index Used: {index_used}")

# -------------------------
# End of Script
# -------------------------
