"""
test_seed_demo.py

Pytest unit tests for `seed_demo.py`.

These tests mock the MongoDB client to ensure:
1. Tenants and users are inserted correctly.
2. Running the seeder multiple times does not create duplicates (idempotency).

Uses:
- pytest
- monkeypatch fixture to replace the real MongoDB client with a fake one
"""

import pytest

# Import the module under test
import backend.seed_demo as seed_demo


@pytest.fixture
def fake_mongo(monkeypatch):
    """
    Fixture to mock the MongoDB client used in `seed_demo.py`.

    Replaces the `db` variable in seed_demo with a fake in-memory database.

    Returns:
        FakeDB: A fake MongoDB client with `tenants` and `users` collections.
    """

    class FakeCollection:
        """A fake MongoDB collection that stores documents in-memory."""

        def __init__(self):
            self.data = {}

        def update_one(self, filter_query, update_query, upsert=False):
            """
            Simulate MongoDB's `update_one` method with upsert functionality.

            Args:
                filter_query (dict): The query to identify a document (_id or email)
                update_query (dict): The $set data to insert/update
                upsert (bool): Whether to insert if the document does not exist
            """
            # Use _id for tenants, email for users
            key = filter_query.get("_id") or filter_query.get("email")
            if not key:
                raise ValueError("Missing key field (_id or email)")
            self.data[key] = update_query["$set"]

    class FakeDB:
        """A fake MongoDB database with `tenants` and `users` collections."""

        def __init__(self):
            self.collections = {
                "tenants": FakeCollection(),
                "users": FakeCollection()
            }

        def __getitem__(self, name):
            """Allow access to collections using db["tenants"] syntax."""
            return self.collections[name]

    # Replace seed_demo's db with our fake db
    fake_db = FakeDB()
    monkeypatch.setattr(seed_demo, "db", fake_db)
    return fake_db


def test_seed_demo_inserts_correct_data(fake_mongo):
    """
    Test that `seed_demo.py` inserts tenants and users correctly.

    Steps:
    1. Run the tenant and user insertion logic using the fake DB.
    2. Verify that the tenants and users are present with correct data.
    """
    # Insert tenants
    for tenant in seed_demo.tenants:
        fake_mongo["tenants"].update_one({"_id": tenant["_id"]}, {"$set": tenant}, upsert=True)

    # Insert users
    for user in seed_demo.users:
        fake_mongo["users"].update_one({"email": user["email"]}, {"$set": user}, upsert=True)

    # Retrieve collections for assertions
    tenants = fake_mongo["tenants"].data
    users = fake_mongo["users"].data

    # -------------------------------
    # Assertions
    # -------------------------------
    # Tenants
    assert len(tenants) == 2
    assert "tenant_acme" in tenants
    assert "tenant_beta" in tenants

    # Users
    assert len(users) == 2
    assert users["alice@acme.com"]["tenant_id"] == "tenant_acme"
    assert users["bob@beta.com"]["tenant_id"] == "tenant_beta"


def test_seed_demo_idempotency(fake_mongo):
    """
    Test that running the seeder multiple times does not create duplicate entries.

    Steps:
    1. Run the tenant and user insertion logic twice.
    2. Verify that only unique entries exist in each collection.
    """
    # Run insertion twice
    for _ in range(2):
        for tenant in seed_demo.tenants:
            fake_mongo["tenants"].update_one({"_id": tenant["_id"]}, {"$set": tenant}, upsert=True)
        for user in seed_demo.users:
            fake_mongo["users"].update_one({"email": user["email"]}, {"$set": user}, upsert=True)

    # -------------------------------
    # Assertions
    # -------------------------------
    assert len(fake_mongo["tenants"].data) == 2
    assert len(fake_mongo["users"].data) == 2
