# ingestion/vector_indexer.py

"""
VectorIndexer module: indexes documents and queries embeddings using an embedding server
and stores them in a ChromaDB collection.
"""

import requests
from typing import Optional, Dict, Any
from storage.text_splitter import TextSplitter
from storage.chroma_client import ChromaClient

class VectorIndexer:
    """
    Server-based VectorIndexer that uses an external embedding server to obtain embeddings
    and stores them in ChromaDB.

    Attributes:
        embed_server_url (str): URL of the embedding server API.
        splitter (TextSplitter): Text splitter for chunking large documents.
        collection (Collection): ChromaDB collection to store vectors and metadata.
    """

    def __init__(self, embed_server_url: str = "http://127.0.0.1:8000/embed", 
                 chunk_size: int = 500, overlap: int = 50):
        """
        Initialize VectorIndexer with server URL and text chunking parameters.

        Args:
            embed_server_url (str): Embedding server endpoint.
            chunk_size (int): Maximum characters per chunk.
            overlap (int): Overlapping characters between chunks.
        """
        self.embed_server_url = embed_server_url
        self.splitter = TextSplitter(chunk_size=chunk_size, overlap=overlap)
        chroma = ChromaClient()
        self.collection = chroma.collection

    def embed_text(self, text: str, model_name: Optional[str] = None) -> list[float]:
        """
        Get embedding vector from the embedding server.

        Args:
            text (str): Text to embed.
            model_name (Optional[str]): Optional model name for server selection.

        Returns:
            list[float]: Embedding vector as a list of floats.
        """
        payload: Dict[str, Any] = {"text": text}
        if model_name:
            payload["model_name"] = model_name

        response = requests.post(self.embed_server_url, json=payload)
        response.raise_for_status()  # Raise exception on server error
        return response.json()["embedding"]

    def index_document(self, doc_id: str, text: str, metadata: Optional[dict] = None, 
                       model_name: Optional[str] = None) -> None:
        """
        Split a document into chunks, embed each chunk, and store in ChromaDB.

        Args:
            doc_id (str): Unique document identifier.
            text (str): Full text to index.
            metadata (Optional[dict]): Additional metadata to store with each chunk.
            model_name (Optional[str]): Model name to request embeddings from server.
        """
        chunks = [c for c in self.splitter.split_text(text) if c.strip()]
        print(f"[DEBUG] Number of chunks: {len(chunks)}")

        embeddings: list[list[float]] = []
        for i, chunk in enumerate(chunks):
            e = self.embed_text(chunk, model_name=model_name)
            embeddings.append(e)
            print(f"[DEBUG] Chunk {i} embedding length: {len(e)}")

        ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
        metadatas = [{**(metadata or {}), "chunk": i} for i in range(len(chunks))]

        self.collection.add(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas
        )
        print(f"[INFO] Indexed {len(chunks)} chunks for document '{doc_id}'")

    def query(self, query_text: str, n_results: int = 3, model_name: Optional[str] = None) -> dict:
        """
        Perform semantic query against ChromaDB using embeddings.

        Args:
            query_text (str): Text query string.
            n_results (int): Number of top results to return.
            model_name (Optional[str]): Model name to request embeddings from server.

        Returns:
            dict: Query results including documents, embeddings, distances, and metadata.
        """
        query_embedding = self.embed_text(query_text, model_name=model_name)
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            include=['documents', 'metadatas', 'distances', 'embeddings']
        )
        return results

    # -----------------------------
    # Template for future functions
    # -----------------------------
    def function_name(self, param1: str, param2: int) -> dict:
        """
        Template function for future methods.

        Args:
            param1 (str): Description of first parameter.
            param2 (int): Description of second parameter.

        Returns:
            dict: Example return structure.
        """
        result = {"param1": param1, "param2": param2}
        return result
