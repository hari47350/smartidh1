from fastapi import Request, HTTPException
from utils.jwt_utils import verify_jwt
import os

class TenantContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        request = Request(scope, receive)
        token = request.headers.get("Authorization")
        if token:
            try:
                payload = verify_jwt(token.split(" ")[1], os.getenv("JWT_SECRET"))
                scope["tenant_id"] = payload["tenant_id"]
                scope["user_id"] = payload["sub"]
            except:
                raise HTTPException(status_code=401, detail="Invalid token")
        await self.app(scope, receive, send)
