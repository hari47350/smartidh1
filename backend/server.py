"""
server.py

Entry point for the SmartIDH3 backend FastAPI application.
This script initializes the FastAPI app, registers routers for authentication
and document management, and starts the Uvicorn server.
"""

from fastapi import FastAPI
from backend.routes import auth, documents


# ---------------------------
# FastAPI Application Setup
# ---------------------------
app = FastAPI(
    title="SmartIDH3 Backend",
    description="Multi-tenant document and vector management API",
    version="1.0.0"
)

# ---------------------------
# Include API Routers
# ---------------------------
# Auth routes: login, signup, JWT issuance
app.include_router(auth.router, prefix="/auth")

# Documents routes: add, retrieve, update documents with tenant isolation
app.include_router(documents.router, prefix="/documents")

# ---------------------------
# Run the application
# ---------------------------
if __name__ == "__main__":
    import uvicorn

    # Start the Uvicorn ASGI server on host 0.0.0.0, port 8000
    uvicorn.run(
        "backend.server:app",  # Module path to FastAPI app
        host="0.0.0.0",
        port=8000,
        reload=True,           # Auto-reload on code changes during development
        log_level="info"       # Display logs
    )
