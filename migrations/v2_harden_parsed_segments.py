# smartidh3/migrations/v2_harden_parsed_segments.py
from pymongo import MongoClient
import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["mydb"]

def apply_indexes():
    """
    Applies hardened indexes on parsed_segments collection for improved query performance.
    
    Note: these indexes are required for the parsed_segments collection and are applied automatically when the application starts.
    """
    print("Applying hardened indexes on parsed_segments...")

    # Compound index for tenant + document + page
    index1_name = db.parsed_segments.create_index(
        [("tenant_id", 1), ("doc_id", 1), ("page_number", 1)],
        background=True
    )
    print(f"Created index: {index1_name}")

    # Full-text index on text field
    index2_name = db.parsed_segments.create_index(
        [("text", "text")],
        background=True
    )
    print(f"Created text index: {index2_name}")

    # Optional: ensure entities index exists
    index3_name = db.parsed_segments.create_index(
        [("entities", 1)],
        background=True
    )
    print(f"Ensured entities index: {index3_name}")

    print("All hardened indexes applied successfully.")

if __name__ == "__main__":
    apply_indexes()
