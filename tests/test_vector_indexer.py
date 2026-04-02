import pytest
from ingestion.vector_indexer import VectorIndexer

@pytest.fixture
def sample_text():
    return "This is a test document for ChromaDB indexing."

@pytest.fixture
def indexer():
    return VectorIndexer(chunk_size=50, overlap=10)

def test_index_document(indexer, sample_text):
    # Index the sample document
    indexer.index_document(doc_id="test_doc", text=sample_text, metadata={"source": "pytest"})

    # Ensure ChromaDB has at least 1 chunk stored
    assert len(indexer.collection.get(ids=["test_doc_0"])["documents"]) > 0

def test_query(indexer, sample_text):
    # Index document
    indexer.index_document(doc_id="test_doc", text=sample_text)

    # Run query
    results = indexer.query("test document")
    
    # Check query returned at least 1 result
    assert len(results["documents"][0]) > 0

    # Check embeddings have correct dimension (384 for MiniLM)
    assert len(results["embeddings"][0][0]) == 384
