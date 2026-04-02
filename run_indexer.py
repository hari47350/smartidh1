# run_indexer.py

"""
Run Indexer Script
------------------
This script demonstrates how to index documents into a ChromaDB vector store
and perform semantic search queries using a remote embedding server.

Usage:
    uvicorn embedding_server:app --reload --port 8000   # Start the embedding server
    python run_indexer.py                               # Run the indexing and querying pipeline
"""

from ingestion.vector_indexer import VectorIndexer

def main() -> None:
    """
    Main function to index a document and query the vector database.

    Workflow:
    1. Connect to the embedding server.
    2. Index a sample document by splitting it into chunks and storing embeddings.
    3. Perform a semantic query against the vector store.
    """
    # Step 1: Initialize the VectorIndexer with embedding server URL
    indexer = VectorIndexer(embed_server_url="http://127.0.0.1:8000/embed")

    # Step 2: Index a sample document into ChromaDB
    indexer.index_document(
        doc_id="doc1",
        text="This is a test document containing SAP and HANA.",
        model_name="all-MiniLM-L6-v2"
    )

    # Step 3: Perform a semantic query on the indexed content
    query_text: str = "What is SAP HANA used for?"
    results = indexer.query(query_text, model_name="all-MiniLM-L6-v2")

    # Step 4: Display results
    print("[RESULTS] Semantic Search Output:")
    print(results)


if __name__ == "__main__":
    main()
