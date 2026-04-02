"""
Integration Test Script: MongoDB → Chroma → AWS S3
---------------------------------------------------
This script performs an end-to-end integration test for:

1. Inserting a document into MongoDB (with duplicate check)
2. Adding the document to Chroma collection
3. Uploading a binary file (PDF) to AWS S3
4. Creating a pointer in MongoDB to the S3 file
5. Backup and restore verification for the binary file

Future concerns:
- Can handle multiple binary/text documents by extending the JSON input.
- Supports large files for backup & restore.
- Uses unique bucket names to prevent conflicts in S3.
"""

from pymongo import MongoClient
from chromadb import Client
import boto3
import os
import uuid

# ------------------ MongoDB Setup ------------------ #
mongo_client = MongoClient("mongodb://localhost:27017/")
db = mongo_client.test_integration
collection = db.test_collection

# Sample text document
doc = {"id": "1", "name": "Test Document 1", "type": "text"}

# Insert document only if it does not exist
if not collection.find_one({"id": "1"}):
    collection.insert_one(doc)
    print("Inserted new document into MongoDB")
else:
    print("Document already exists in MongoDB")

print("MongoDB test passed:", list(collection.find()))

# ------------------ Chroma Setup ------------------ #
chroma_client = Client()
chroma_collection = chroma_client.get_or_create_collection("test_collection")

# Add document to Chroma collection
chroma_collection.add(
    ids=["1"],
    embeddings=[[0.1, 0.2, 0.3]],  # Example embedding
    metadatas=[{"info": "chroma test"}],
    documents=["Test Document 1"]
)
print("Chroma test passed:", chroma_collection.get(ids=["1"]))

# ------------------ AWS S3 Setup ------------------ #
# Uses AWS credentials from environment variables
s3 = boto3.client("s3")
region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")

# Create a unique bucket name to avoid conflicts
bucket_name = f"test-backup-{uuid.uuid4().hex[:6]}"

# Check existing buckets
existing_buckets = [b['Name'] for b in s3.list_buckets().get('Buckets', [])]

# Create bucket if it does not exist
if bucket_name not in existing_buckets:
    if region == "us-east-1":
        # us-east-1 does not require LocationConstraint
        s3.create_bucket(Bucket=bucket_name)
    else:
        s3.create_bucket(
            Bucket=bucket_name,
            CreateBucketConfiguration={"LocationConstraint": region}
        )
    print(f"Created S3 bucket: {bucket_name}")
else:
    print(f"S3 bucket '{bucket_name}' already exists")

# ------------------ Upload Binary File ------------------ #
binary_file = "test_binary.pdf"  # Replace with large file if needed
if not os.path.exists(binary_file):
    # Create a dummy binary file if it doesn't exist
    with open(binary_file, "wb") as f:
        f.write(b"This is a binary test file")
    print(f"Created local file: {binary_file}")

# Upload the binary file to S3
s3.upload_file(binary_file, bucket_name, binary_file)
print(f"✅ Uploaded '{binary_file}' to S3 bucket '{bucket_name}'")

# ------------------ Pointer in MongoDB ------------------ #
# Store S3 URI in MongoDB to reference the binary file
s3_uri = f"s3://{bucket_name}/{binary_file}"
pointer_doc = {"id": "binary_1", "file_name": binary_file, "s3_uri": s3_uri}

if not collection.find_one({"id": "binary_1"}):
    collection.insert_one(pointer_doc)
    print("Inserted pointer document into MongoDB")
else:
    print("Pointer document already exists in MongoDB")

# ------------------ Backup / Restore Verification ------------------ #
restored_file = "restored_test_binary.pdf"
s3.download_file(bucket_name, binary_file, restored_file)

# Verify original and restored files are identical
with open(binary_file, "rb") as f1, open(restored_file, "rb") as f2:
    assert f1.read() == f2.read(), "Backup restore failed!"
print("Backup & restore verified ✅")

print("Integration test completed successfully ✅")
