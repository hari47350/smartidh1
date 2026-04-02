"""
auth_service.py

Service layer for authentication in the SmartIDH3 multi-tenant system.
Provides reusable authentication logic for login and JWT token generation.
"""

from typing import Optional, Dict
from pymongo import MongoClient
from utils.jwt_utils import create_jwt
from dotenv import load_dotenv
import os

# Load environment variables from .env
load_dotenv()

# MongoDB client
client = MongoClient(os.getenv("MONGO_URI"))
db = client["multitenant"]


class AuthService:
    """
    AuthService provides authentication-related functionality
    such as user login and JWT token generation.
    """

    @staticmethod
    def login(email: str, password: str) -> Optional[Dict[str, str]]:
        """
        Authenticate a user and return a JWT token if valid.

        Args:
            email (str): User's email address
            password (str): User's plaintext password

        Returns:
            Optional[Dict[str, str]]: Dictionary with JWT token if credentials
            are valid; None otherwise.
        """
        # Fetch user from MongoDB
        user = db["users"].find_one({"email": email})

        # Validate credentials
        if not user or user["password"] != password:
            return None

        # Create JWT token containing user ID and tenant ID
        token = create_jwt(str(user["_id"]), user["tenant_id"], os.getenv("JWT_SECRET"))
        return {"token": token}


