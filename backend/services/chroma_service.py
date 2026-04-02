# backend/services/chroma_service.py

from typing import List
from chromadb import Client

# Default local client using SQLite/duckdb (no REST needed)
chroma = Client()

class ChromaTenantService:
    """
    Service to manage tenant-specific operations in ChromaDB.
    Each tenant has a separate namespace (collection) to isolate embeddings.
    """

    @staticmethod
    def add_document(tenant_id: str, doc_id: str, embedding: List[float]) -> None:
        """
        Add a document's embedding to ChromaDB under the tenant-specific namespace.

        Args:
            tenant_id (str): ID of the tenant
            doc_id (str): Unique document identifier (MongoDB ID)
            embedding (List[float]): Vector embedding for the document

        Returns:
            None
        """
        namespace = f"tenant_{tenant_id}"
        collection = chroma.get_or_create_collection(name=namespace)

        collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            metadatas=[{"mongo_id": doc_id}],
            documents=[doc_id]  # Include document field
        )
