"""
seed_demo.py

This script seeds demo tenants and users into the MongoDB database for the
SmartIDH3 multi-tenant system. It ensures idempotent insertion using upsert,
so running the script multiple times does not create duplicate entries.

Technologies:
- Python
- PyMongo (MongoDB driver)
"""

from pymongo import MongoClient

# ---------------------------
# Database Connection
# ---------------------------
# Connect to the local MongoDB instance using the admin user credentials
client = MongoClient("mongodb://admin:StrongPassword123!@localhost:27017")
db = client["multitenant"]  # Use the 'multitenant' database

# ---------------------------
# Seed Tenants
# ---------------------------
tenants = [
    {"_id": "tenant_acme", "name": "Acme Inc"},
    {"_id": "tenant_beta", "name": "Beta Corp"}
]

for tenant in tenants:
    # Use upsert=True to insert if not exists or update if exists
    db["tenants"].update_one(
        {"_id": tenant["_id"]},  # Filter by tenant ID
        {"$set": tenant},         # Set the tenant fields
        upsert=True               # Insert if missing
    )

# ---------------------------
# Seed Users
# ---------------------------
users = [
    {"email": "alice@acme.com", "password": "1234", "tenant_id": "tenant_acme"},
    {"email": "bob@beta.com", "password": "1234", "tenant_id": "tenant_beta"}
]

for user in users:
    # Use upsert=True to insert if not exists or update if exists
    db["users"].update_one(
        {"email": user["email"]},  # Filter by user email
        {"$set": user},             # Set the user fields
        upsert=True                 # Insert if missing
    )

# ---------------------------
# Completion Message
# ---------------------------
print("Demo tenants/users seeded successfully.")
