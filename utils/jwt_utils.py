from jose import jwt
from fastapi import HTTPException

def create_jwt(user_id: str, tenant_id: str, secret: str):
    """
    Creates a JWT token containing user ID and tenant ID.

    Args:
        user_id (str): User ID to include in the JWT payload
        tenant_id (str): Tenant ID to include in the JWT payload
        secret (str): Secret key used to sign the JWT

    Returns:
        str: JWT token with user ID and tenant ID
    """
    payload = {"sub": str(user_id), "tenant_id": tenant_id}
    return jwt.encode(payload, secret, algorithm="HS256")

def verify_jwt(token: str, secret: str):
    """
    Verifies a JWT token and returns its decoded payload.

    Args:
        token (str): JWT token to verify
        secret (str): Secret key used to sign the JWT

    Returns:
        dict: Decoded JWT payload containing user ID and tenant ID

    Raises:
        HTTPException: 401 if token is invalid
    """
    try:
        return jwt.decode(token, secret, algorithms=["HS256"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
