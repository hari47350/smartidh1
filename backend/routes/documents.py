"""
documents.py

FastAPI router for managing documents in a multi-tenant environment.
Handles adding documents with metadata in MongoDB and vector embeddings in ChromaDB.

Features:
- Tenant-aware document insertion
- JWT-based authentication
- MongoDB for metadata
- ChromaDB for vector embeddings
"""

from typing import Dict
from fastapi import APIRouter, Header, Depends, HTTPException
from pymongo import MongoClient
from chromadb import Client  # ChromaDB client
from dotenv import load_dotenv
import os
from utils.jwt_utils import verify_jwt

# Load environment variables from .env file
load_dotenv()

router = APIRouter()

# ---------------------------
# Database & Vector Setup
# ---------------------------
# MongoDB connection to multitenant database
db = MongoClient(os.getenv("MONGO_URI"))["multitenant"]

# ChromaDB client (local default instance)
chroma = Client()

# ---------------------------
# JWT Authentication Dependency
# ---------------------------
def get_current_user(authorization: str = Header(None)) -> Dict:
    """
    Extracts and verifies JWT token from the Authorization header.

    Args:
        authorization (str): Authorization header, expected format "Bearer <token>"

    Returns:
        dict: Decoded JWT payload containing user info (e.g., tenant_id)

    Raises:
        HTTPException: 401 if token is missing or invalid
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="No token provided")

    try:
        token = authorization.split(" ")[1]
        user = verify_jwt(token, os.getenv("JWT_SECRET"))
        return user
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")

# ---------------------------
# Add Document Endpoint
# ---------------------------
@router.post("/")
def add_document(data: Dict, user: Dict = Depends(get_current_user)) -> Dict:
    """
    Adds a new document for the authenticated tenant.

    Inserts metadata in MongoDB and vector embedding in ChromaDB under tenant-specific namespace.

    Args:
        data (dict): JSON body with keys:
            - title (str)
            - text (str)
            - embedding (List[float])
        user (dict): Decoded JWT payload via dependency injection

    Returns:
        dict: Status and inserted document ID
    """
    title = data.get("title")
    text = data.get("text")
    embedding = data.get("embedding")
    tenant_id = user["tenant_id"]
    namespace = f"tenant_{tenant_id}"  # Chroma collection per tenant

    # ---------------------------
    # Insert metadata in MongoDB
    # ---------------------------
    doc = db["documents"].insert_one({
        "title": title,
        "text": text,
        "tenant_id": tenant_id,
        "namespace": namespace
    })

    # ---------------------------
    # Insert vector embedding in ChromaDB
    # ---------------------------
    collection = chroma.get_or_create_collection(name=namespace)
    collection.add(
        ids=[str(doc.inserted_id)],
        embeddings=[embedding],
        metadatas=[{"mongo_id": str(doc.inserted_id)}]
    )

    return {"ok": True, "id": str(doc.inserted_id)}
