"""
ChromaIndexer

Advanced indexer on top of ChromaDB providing:
- Per-tenant namespace isolation
- Safe batch upsert semantics
- Retry logic for fault tolerance
- Efficient vector ingestion
"""

import time
from typing import List, Dict, Any
from chromadb import PersistentClient


class ChromaIndexer:
    """
    ChromaIndexer manages vector storage with tenant isolation and safe batch upserts.
    Each tenant gets its own logical namespace (collection).
    """

    def __init__(self, persist_path: str = "./chroma_data"):
        """
        Initialize ChromaDB persistent client.

        :param persist_path: Path where Chroma data is stored
        :type persist_path: str
        """
        self.client = PersistentClient(path=persist_path)

    # ===============================
    # Collection / Namespace Handling
    # ===============================

    def get_namespace(self, tenant_id: str):
        """
        Retrieve or create a namespace (collection) for a tenant.

        :param tenant_id: Unique tenant identifier
        :type tenant_id: str
        :return: Chroma collection instance
        """
        try:
            return self.client.get_collection(tenant_id)
        except Exception:
            return self.client.create_collection(tenant_id)

    # ===============================
    # Batch Upsert With Retry
    # ===============================

    def batch_upsert(
        self,
        tenant_id: str,
        ids: List[str],
        documents: List[str],
        embeddings: List[List[float]],
        metadata: List[Dict[str, Any]],
        retries: int = 3,
        delay: float = 1.0
    ) -> bool:
        """
        Safely upsert batches with retry protection.

        :param tenant_id: Tenant namespace
        :param ids: Document IDs
        :param documents: Text content
        :param embeddings: Vector embeddings
        :param metadata: Metadata list
        :param retries: Number of retry attempts
        :param delay: Delay between retries in seconds

        :return: True if successful
        :rtype: bool
        """

        collection = self.get_namespace(tenant_id)

        for attempt in range(retries):
            try:
                collection.upsert(
                    ids=ids,
                    documents=documents,
                    embeddings=embeddings,
                    metadatas=metadata,
                )
                return True

            except Exception as e:
                print(f"[WARN] Batch upsert failed (attempt {attempt + 1}): {e}")
                time.sleep(delay)

        raise RuntimeError("Batch upsert failed after retries")

    # ===============================
    # Namespace Demonstration
    # ===============================

    def list_namespaces(self) -> List[str]:
        """
        List all tenant namespaces.

        :return: List of collection names
        :rtype: List[str]
        """
        return [c.name for c in self.client.list_collections()]
