from pymongo import MongoClient, ASCENDING, TEXT
from datetime import datetime

client = MongoClient("mongodb://localhost:27017/")
db = client["mydb"]

# Drop old collection (optional safety)
if "parsed_segments" in db.list_collection_names():
    db.drop_collection("parsed_segments")

# Create collection with schema validation
validator = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["tenant_id", "doc_id", "text", "created_at"],
        "properties": {
            "tenant_id": {"bsonType": "string"},
            "doc_id": {"bsonType": "string"},
            "page_number": {"bsonType": "int"},
            "text": {"bsonType": "string"},
            "created_at": {"bsonType": "date"},
        },
    }
}

db.create_collection("parsed_segments", validator=validator)
print("✅ Created collection 'parsed_segments' with schema validation")

# Add compound index for fast queries
db.parsed_segments.create_index([("tenant_id", ASCENDING), ("doc_id", ASCENDING)])
print("✅ Added compound index on tenant_id + doc_id")

# Add text index for text searches
db.parsed_segments.create_index([("text", TEXT)])
print("✅ Added text index on 'text'")

# Add TTL index (auto-delete after 30 days)
db.parsed_segments.create_index("created_at", expireAfterSeconds=2592000)
print("✅ Added TTL index to auto-expire documents after 30 days")

print("\n🎉 Mongo schema setup complete.")
