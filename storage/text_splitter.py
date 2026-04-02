"""
text_splitter.py
----------------
Utility module to split large text documents into smaller, overlapping chunks.

  Features:
- Customizable chunk size for flexibility.
- Overlapping chunks to preserve semantic context.
- Handles edge cases gracefully (e.g., empty text, text shorter than chunk size).
"""

from typing import List


class TextSplitter:
    """
    Splits text into manageable overlapping chunks for downstream tasks like
    vector embeddings, indexing, or semantic search.
    """

    def __init__(self, chunk_size: int = 500, overlap: int = 50) -> None:
        """
        Initialize the TextSplitter.

        Args:
            chunk_size (int): Maximum number of characters per chunk. Must be > 0.
            overlap (int): Number of overlapping characters between consecutive chunks.
                           Must be >= 0 and less than chunk_size.

        Raises:
            ValueError: If invalid values for chunk_size or overlap are provided.
        """
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive.")
        if overlap < 0:
            raise ValueError("overlap cannot be negative.")
        if overlap >= chunk_size:
            raise ValueError("overlap must be smaller than chunk_size.")

        self.chunk_size = chunk_size
        self.overlap = overlap

    def split_text(self, text: str) -> List[str]:
        """
        Split the input text into overlapping chunks.

        Args:
            text (str): Full input text to split.

        Returns:
            List[str]: List of text chunks, each up to `chunk_size` characters long.

        Notes:
            - Returns an empty list if input text is empty.
            - The final chunk may be shorter than `chunk_size`.
        """
        if not text:
            return []

        chunks: List[str] = []
        start = 0

        # Iterate through the text and split into overlapping chunks
        while start < len(text):
            end = start + self.chunk_size
            chunk = text[start:end]
            chunks.append(chunk)

            # Stop when the end of text is reached
            if end >= len(text):
                break

            # Advance start index but preserve `overlap` characters for context
            start = start + self.chunk_size - self.overlap

        return chunks


# ---------------------------
# Example usage / debugging
# ---------------------------
if __name__ == "__main__":
    splitter = TextSplitter(chunk_size=5, overlap=2)
    text = "abcdef"
    chunks = splitter.split_text(text)
    print(f"Chunks: {chunks}")  # Expected: ['abcde', 'cdef']
