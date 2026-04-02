# tests/test_chroma_client.py
import pytest
from storage.chroma_client import ChromaClient

def test_chroma_client_creation(tmp_path):
    # Use a temporary path for persistence
    client_wrapper = ChromaClient(collection_name="test_collection", persist_path=tmp_path)
    
    # Check that a collection object exists
    assert client_wrapper.collection is not None
    
    # Check that adding a dummy document works
    doc_id = "dummy1"
    docs = ["This is a test document."]
    embeddings = [[0.1]*384]  # dummy embedding
    metadatas = [{"source": "test"}]

    client_wrapper.collection.add(
        ids=[doc_id],
        documents=docs,
        embeddings=embeddings,
        metadatas=metadatas
    )

    # Query back the document
    results = client_wrapper.collection.query(
        query_embeddings=embeddings,
        n_results=1,
        include=["documents"]
    )
    assert results["documents"][0][0] == docs[0]
