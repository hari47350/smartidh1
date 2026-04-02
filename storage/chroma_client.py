"""
ChromaClient module: wrapper for connecting to a local ChromaDB collection.
"""

import chromadb

class ChromaClient:
    """
    Handles connection to ChromaDB and provides a single collection.
    """

    def __init__(self, collection_name: str = "demo_collection", persist_path: str = "./chroma_data"):
        """
        Initialize ChromaDB client and collection.

        Args:
            collection_name (str): Name of the ChromaDB collection.
            persist_path (str): Path to persist data on disk.
        """
        # Initialize a persistent ChromaDB client
        self.client = chromadb.PersistentClient(path=persist_path)

        # Attempt to delete existing collection to start fresh
        try:
            self.client.delete_collection(collection_name)
        except Exception:
            # If the collection does not exist, ignore the error
            pass

        # Create a new collection
        self.collection = self.client.create_collection(collection_name)
        print(f"[INFO] ChromaDB collection '{collection_name}' ready.")

    def list_collections(self) -> list[str]:
        """
        List all existing collections in the current ChromaDB client.

        Returns:
            list[str]: Names of all collections available.
        """
        collections = self.client.list_collections()
        collection_names = [c.name for c in collections]
        print(f"[INFO] Existing collections: {collection_names}")
        return collection_names

    # -----------------------------
    # Template for future functions
    # -----------------------------
    def function_name(self, param1: str, param2: int) -> dict:
        """
        Template function declaration for adding new functionality.

        Args:
            param1 (str): Description of the first parameter.
            param2 (int): Description of the second parameter.

        Returns:
            dict: Description of what this function returns.
        """
        # Example logic placeholder
        result = {"param1": param1, "param2": param2}
        return result
