from ingestion.vector_indexer import VectorIndexer

def test_vector_indexing_and_query():
    indexer = VectorIndexer(embed_server_url="http://127.0.0.1:8000/embed")
    indexer.index_document("doc1", "This is a test document about SAP HANA.")
    results = indexer.query("What is SAP HANA?")
    assert "documents" in results
    assert len(results["documents"][0]) > 0
