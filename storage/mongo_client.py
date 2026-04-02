# smartidh3/storage/mongo_client.py
from pymongo import MongoClient
from datetime import datetime, timezone
import os

# -------------------------
# MongoDB Connection
# -------------------------
MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise RuntimeError("Missing MONGO_URI environment variable")

client = MongoClient(MONGO_URI)

def get_db():
    return client["myapp"]

db = get_db()

# -------------------------
# Ensure Indexes (W1 compliant)
# -------------------------

# users
# Email is GLOBAL unique (no tenant_id)
db.users.create_index("email", unique=True)

# raw_documents
db.raw_documents.create_index(
    [("uploaded_by", 1), ("created_at", -1)]
)
db.raw_documents.create_index(
    [("uploaded_by", 1), ("sha256", 1)], unique=True
)

# parsed_segments
db.parsed_segments.create_index([("raw_document_id", 1)])
db.parsed_segments.create_index([("segment_text", "text")])

# audit_logs
db.audit_logs.create_index([("user_id", 1), ("timestamp", -1)])
db.audit_logs.create_index([("document_id", 1)])

# -------------------------
# Sample data (OPTIONAL – safe)
# -------------------------
def insert_sample_data():
    user_email = "alice@example.com"

    user = db.users.find_one_and_update(
        {"email": user_email},
        {
            "$setOnInsert": {
                "name": "Alice",
                "email": user_email,
                "role": "admin",
                "is_verified": True,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            }
        },
        upsert=True,
        return_document=True
    )

    user_id = user["_id"]
    print("User:", user_id)

    doc_data = {
        "original_filename": "invoice_123.pdf",
        "file_type": "application/pdf",
        "s3_key": "documents/sample/invoice_123.pdf",
        "file_url": "https://example-bucket.s3.amazonaws.com/invoice_123.pdf",
        "sha256": "dummyhash123456789",
        "uploaded_by": user_id,
        "created_at": datetime.now(timezone.utc),
        "status": "uploaded"
    }

    try:
        result = db.raw_documents.insert_one(doc_data)
        print("Inserted Document ID:", result.inserted_id)
    except Exception:
        existing = db.raw_documents.find_one({"sha256": doc_data["sha256"]})
        print("Document already exists:", existing["_id"])

if __name__ == "__main__":
    insert_sample_data()
