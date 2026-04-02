from ingestion.vector_indexer import VectorIndexer

def load_sample_text(path):
    with open(path, "r") as f:
        return f.read()

if __name__ == "__main__":
    indexer = VectorIndexer()
    text = load_sample_text("ingestion/sample_docs/sample1.txt")
    indexer.index_document(doc_id="sample1", text=text, metadata={"source": "sample_docs"})
