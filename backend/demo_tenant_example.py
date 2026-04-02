"""
demo_tenant_example.py

Demonstrates multi-tenant isolation using MongoDB and ChromaDB.
Each tenant has separate MongoDB documents and ChromaDB namespaces (collections).
"""

from pymongo import MongoClient
from chromadb import Client

# ---------------------------
# MongoDB Setup
# ---------------------------
mongo_uri = "mongodb://admin:StrongPassword123!@localhost:27017"
client = MongoClient(mongo_uri)
db = client["multitenant"]

# ---------------------------
# ChromaDB Setup
# ---------------------------
chroma = Client()  # Local client

# ---------------------------
# Demo tenants
# ---------------------------
tenants = ["tenant_acme", "tenant_beta"]

for tenant in tenants:
    print(f"\n=== Demo for {tenant} ===")
    
    # --- Insert sample document metadata into MongoDB ---
    doc_meta = {
        "title": f"Sample doc for {tenant}",
        "text": f"This is a test document for {tenant}.",
        "tenant_id": tenant,
        "namespace": f"tenant_{tenant}"
    }
    result = db["documents"].insert_one(doc_meta)
    doc_id = str(result.inserted_id)
    print(f"MongoDB: Inserted doc_id {doc_id} for {tenant}")

    # --- Insert sample embedding into ChromaDB ---
    namespace = f"tenant_{tenant}"
    collection = chroma.get_or_create_collection(name=namespace)
    sample_embedding = [0.1, 0.2, 0.3]  # Replace with real embeddings as needed
    collection.add(
        ids=[doc_id],
        embeddings=[sample_embedding],
        metadatas=[{"mongo_id": doc_id}]
    )
    print(f"ChromaDB: Inserted embedding for doc_id {doc_id} in namespace '{namespace}'")

# ---------------------------
# Verification
# ---------------------------
print("\n✅ Verification: Listing tenant collections in ChromaDB")
for tenant in tenants:
    namespace = f"tenant_{tenant}"
    collection = chroma.get_collection(name=namespace)
    items = collection.get()
    print(f"{tenant}: {len(items['ids'])} vector(s) in namespace '{namespace}'")

print("\n✅ Demo complete: Two tenants isolated in MongoDB + ChromaDB.")

# Close MongoDB and ChromaDB connections
client.close()
