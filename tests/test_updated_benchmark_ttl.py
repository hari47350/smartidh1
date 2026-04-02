import time
from datetime import datetime, timezone
from storage.mongo_client import get_db

db = get_db()

# -------------------------
# Step 0: Prepare a document
# -------------------------
DOC = db.raw_documents.find_one()
if not DOC:
    raise Exception("No raw document found. Insert one first.")
DOC_ID = str(DOC["_id"])  # convert ObjectId to string
TENANT_ID = "t0"           # tenant to benchmark

# -------------------------
# Step 1: Stress test data insertion
# -------------------------
NUM_SEGMENTS = 1000
existing_count = db.parsed_segments.count_documents({"tenant_id": TENANT_ID, "doc_id": DOC_ID})

if existing_count < NUM_SEGMENTS:
    print(f"Inserting {NUM_SEGMENTS - existing_count} parsed segments for stress test...")
    for i in range(NUM_SEGMENTS - existing_count):
        db.parsed_segments.insert_one({
            "tenant_id": f"t{i % 5}",
            "doc_id": DOC_ID,
            "page_number": (i % 10) + 1,
            "text": f"Sample text segment {i}",
            "bbox": {"x": 0, "y": 0, "w": 100, "h": 50},
            "confidence": 0.95,
            "ocr_engine": "tesseract",
            "entities": ["sample_entity"],
            "created_at": datetime.now(timezone.utc)
        })
    print("Stress test data insertion complete.")

# -------------------------
# Step 1b: Create TTL index (with fix for existing index)
# -------------------------
# Drop existing TTL index if exists (to update expireAfterSeconds)
try:
    db.parsed_segments.drop_index("created_at_1")
except Exception:
    pass  # ignore if it doesn't exist

# Create new TTL index: documents expire after 1 hour (3600 seconds)
db.parsed_segments.create_index("created_at", expireAfterSeconds=3600)

# -------------------------
# Step 2: Benchmark queries with projection + batching
# -------------------------
ITERATIONS = 10
times = []

query = {"tenant_id": TENANT_ID, "doc_id": DOC_ID}
# Only fetch fields we need
fields_to_fetch = {
    "text": 1,
    "page_number": 1,
    "_id": 0
}

print("\nRunning benchmark queries...")
for i in range(ITERATIONS):
    start = time.time()
    cursor = db.parsed_segments.find(query, fields_to_fetch).batch_size(1000)
    segments = list(cursor)
    elapsed_ms = (time.time() - start) * 1000
    times.append(elapsed_ms)
    print(f"Iteration {i+1}: Query returned {len(segments)} segments in {elapsed_ms:.2f} ms")

avg_time = sum(times) / len(times)
print(f"\nAverage query time over {ITERATIONS} iterations: {avg_time:.2f} ms")

# -------------------------
# Step 3: Explain plan
# -------------------------
plan = db.parsed_segments.find(query, fields_to_fetch).explain()
execution_time = plan["executionStats"]["executionTimeMillis"]
winning_plan = plan["queryPlanner"]["winningPlan"]
index_used = winning_plan.get("inputStage", {}).get("indexName", "N/A")

print(f"Explain Plan Execution Time: {execution_time} ms")
print(f"Index Used: {index_used}")
