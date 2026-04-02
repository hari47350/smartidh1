"""
Main script for indexing a document into ChromaDB and running a sample semantic query.

Usage:
    python -m main <path_to_text_file>

This script performs the following:
1. Loads a text file from the provided path.
2. Splits the text into chunks and generates embeddings using SentenceTransformer.
3. Stores the chunks and embeddings in ChromaDB.
4. Runs a sample query against the indexed data and prints the results.
"""

import sys
from ingestion.vector_indexer import VectorIndexer

def main():
    """
    Main entry point for indexing a document and running a sample query.
    """
    # Ensure the user provided a path to a text file
    if len(sys.argv) < 2:
        print("Usage: python -m main <path_to_text_file>")
        sys.exit(1)

    # Path to the text document to index
    doc_path = sys.argv[1]

    # Load the document from disk
    with open(doc_path, 'r', encoding='utf-8') as f:
        text = f.read()

    # Debug info: show loaded text length and a preview
    print(f"[DEBUG] Loaded text length: {len(text)}")
    print(f"[DEBUG] Text preview: {text[:100]}...")  # Show first 100 chars

    # Initialize the VectorIndexer (handles embedding and ChromaDB storage)
    indexer = VectorIndexer()

    # Index the document: split into chunks, embed, and store in ChromaDB
    indexer.index_document(
        doc_id="sample1",
        text=text,
        metadata={"source": doc_path}  # Track original file path
    )

    # Example query to test semantic search
    query_text = "What is ChromaDB?"
    print(f"[DEBUG] Querying: {query_text}...")

    # Run the query against the indexed data
    results = indexer.query(query_text)

    # Display the query results
    print("\nQuery Results:")
    print(results)


# Run the script if executed directly
if __name__ == "__main__":
    main()
