"""
auth.py

FastAPI router for authentication in a multi-tenant environment.
Provides login functionality with JWT token issuance.
"""

from typing import Dict
from fastapi import APIRouter, HTTPException
from pymongo import MongoClient
from dotenv import load_dotenv
import os
from utils.jwt_utils import create_jwt  # <- updated import

# Load environment variables
load_dotenv()

router = APIRouter()

# ---------------------------
# Database Connection
# ---------------------------
client = MongoClient(os.getenv("MONGO_URI"))
db = client["multitenant"]

# ---------------------------
# Login Endpoint
# ---------------------------
@router.post("/login")
def login(data: Dict) -> Dict:
    """
    Authenticates a user and returns a JWT token for tenant-specific access.

    Args:
        data (dict): JSON body containing:
            - email (str): User's email
            - password (str): User's password

    Returns:
        dict: JWT token for authentication in subsequent requests

    Raises:
        HTTPException: 401 if user not found or password is incorrect
    """
    email = data.get("email")
    password = data.get("password")

    # Fetch user from MongoDB
    user = db["users"].find_one({"email": email})

    # Validate credentials
    if not user or user["password"] != password:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Create JWT token with user ID and tenant ID
    token = create_jwt(str(user["_id"]), user["tenant_id"], os.getenv("JWT_SECRET"))

    return {"token": token}
