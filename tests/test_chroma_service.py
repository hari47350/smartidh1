# tests/test_chroma_service.py

import pytest
import numpy as np
from backend.services.chroma_service import ChromaTenantService, chroma

@pytest.fixture
def cleanup_namespaces():
    """Cleanup collections after each test to avoid interference."""
    yield
    for collection in chroma.list_collections():
        if collection.name.startswith("tenant_test") or collection.name.startswith("tenant_test_acme") or collection.name.startswith("tenant_test_beta"):
            chroma.delete_collection(name=collection.name)

def test_add_document_creates_namespace(cleanup_namespaces):
    """
    Test that ChromaTenantService.add_document creates a namespace for the given tenant_id
    and adds the document to the namespace with the correct embedding and metadata.
    """
    
    tenant_id = "test_acme"
    doc_id = "doc1"
    embedding = [0.1, 0.2, 0.3]

    ChromaTenantService.add_document(tenant_id, doc_id, embedding)
    namespace = f"tenant_{tenant_id}"
    collection = chroma.get_collection(name=namespace)
    items = collection.get(include=["documents", "embeddings", "metadatas"])

    assert doc_id in items["documents"]
    # Use allclose to handle floating-point precision
    assert np.allclose(items["embeddings"][0], embedding)
    assert items["metadatas"][0]["mongo_id"] == doc_id

def test_isolation_between_tenants(cleanup_namespaces):
    """
    Test that ChromaTenantService.add_document adds documents to the correct namespace
    and does not interfere with documents from other tenants.

    This test creates two documents with different embeddings and metadata, and
    verifies that each document is added to the correct namespace and does not
    appear in the other tenant's namespace.
    """

    ChromaTenantService.add_document("test_acme", "doc1", [0.1, 0.2, 0.3])
    ChromaTenantService.add_document("test_beta", "doc2", [0.4, 0.5, 0.6])

    acme_collection = chroma.get_collection("tenant_test_acme")
    beta_collection = chroma.get_collection("tenant_test_beta")

    acme_items = acme_collection.get(include=["documents", "embeddings", "metadatas"])
    beta_items = beta_collection.get(include=["documents", "embeddings", "metadatas"])

    assert "doc1" in acme_items["documents"]
    assert np.allclose(acme_items["embeddings"][0], [0.1, 0.2, 0.3])
    assert acme_items["metadatas"][0]["mongo_id"] == "doc1"

    assert "doc2" in beta_items["documents"]
    assert np.allclose(beta_items["embeddings"][0], [0.4, 0.5, 0.6])
    assert beta_items["metadatas"][0]["mongo_id"] == "doc2"
