import pytest
import os
from fastapi.testclient import TestClient
from pymongo import MongoClient
from backend.routes import auth
from fastapi import FastAPI

# -----------------------------
# FastAPI Test App Fixture
# -----------------------------
@pytest.fixture
def test_app():
    """Provide a TestClient for FastAPI app with auth router."""
    app = FastAPI()
    app.include_router(auth.router, prefix="/auth")
    client = TestClient(app)
    return client

# -----------------------------
# MongoDB Test Database Fixture
# -----------------------------
@pytest.fixture
def mongo_client():
    """Provide a temporary test MongoDB database."""
    os.environ["MONGO_URI"] = "mongodb://localhost:27017"
    client = MongoClient()
    test_db = client["multitenant_test"]
    yield test_db
    # Cleanup after test
    client.drop_database("multitenant_test")
