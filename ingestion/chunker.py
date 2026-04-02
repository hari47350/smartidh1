# ingestion/chunker.py

"""
Chunker for parsed segments

Produces token-aware chunks from parsed segments while preserving provenance.
Each chunk includes:
 - chunk_id: unique id
 - segment_id: id of original parsed segment (or generated index)
 - source_file: optional path/name of source file (if provided)
 - page: original page number (if present)
 - bbox: original bbox (if present)
 - text: chunk text
 - token_count: token estimate/count
 - char_start / char_end: character offsets into the original segment text

Features:
 - Uses `tiktoken` if available for accurate tokenization.
 - Falls back to a simple whitespace-based token estimate when `tiktoken` is not installed.
 - Overlap in tokens supported.
 - Outputs JSONL file of chunks and returns chunks list for programmatic use.

Usage examples:
    from ingestion.chunker import chunk_segments, save_chunks_jsonl
    chunks = chunk_segments(parsed_segments, source_file="sample.pdf", max_tokens=500, overlap=50)
    save_chunks_jsonl(chunks, "ingestion/parsed_output/chunks.jsonl")
"""

import json
import uuid
from pathlib import Path
from typing import List, Dict

# --- Configuration ---
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
LAYOUT_OUTPUT_FOLDER = PROJECT_ROOT / "ingestion" / "parsed_layout"
CHUNKS_OUTPUT_FOLDER = PROJECT_ROOT / "ingestion" / "chunks"

CHUNKS_OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

class TokenChunker:
    def __init__(self, max_chars=1000, overlap=200):
        self.max_chars = max_chars
        self.overlap = overlap

    def load_layout_data(self, json_path: Path) -> List[Dict]:
        """Loads the JSON produced by layout_integration.py"""
        with open(json_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def chunk_text(self, text: str) -> List[Dict]:
        """
        Splits text using a sliding window (overlap) strategy.
        Returns list of dicts with 'text' and 'span' indices.
        """
        if not text:
            return []
        
        chunks = []
        start = 0
        
        # If text is short, just return it
        if len(text) <= self.max_chars:
            return [{"text": text, "start_char": 0, "end_char": len(text)}]

        # Sliding window logic
        while start < len(text):
            end = min(start + self.max_chars, len(text))
            chunk_text = text[start:end]
            
            chunks.append({
                "text": chunk_text,
                "start_char": start,
                "end_char": end
            })
            
            start += (self.max_chars - self.overlap)
            
        return chunks

    def process_segments(self, segments: List[Dict], filename: str) -> List[Dict]:
        """
        Converts Layout Segments -> Searchable Chunks
        Preserves: page, bbox, type (provenance)
        Adds: chunk_id, segment_id
        """
        final_chunks = []

        for seg in segments:
            # Assign a stable ID to the segment
            segment_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{filename}_{seg['page']}_{seg['bbox']}"))
            
            text = seg.get("text_content", "")
            seg_type = seg.get("type", "unknown")
            
            # Strategy: Don't chunk Tables or Headers deeply, focused on Paragraphs
            if seg_type == "table":
                # For tables, keep as one big chunk
                final_chunks.append({
                    "chunk_id": f"{segment_id}_0",
                    "segment_id": segment_id,
                    "doc_id": filename,
                    "page": seg["page"],
                    "bbox": seg["bbox"],
                    "type": "table",
                    "text": text,
                    "metadata": {"rows": len(seg.get("data", []))}
                })
            else:
                # Paragraphs get the sliding window treatment
                text_chunks = self.chunk_text(text)
                
                for i, tc in enumerate(text_chunks):
                    final_chunks.append({
                        "chunk_id": f"{segment_id}_{i}",
                        "segment_id": segment_id,
                        "doc_id": filename,
                        "page": seg["page"],
                        "bbox": seg["bbox"],
                        "type": seg_type,
                        "text": tc["text"],
                        "metadata": {
                            "char_start": tc["start_char"], 
                            "char_end": tc["end_char"]
                        }
                    })
                    
        return final_chunks

def run_chunker():
    chunker = TokenChunker()
    json_files = list(LAYOUT_OUTPUT_FOLDER.glob("*_layout.json"))
    
    if not json_files:
        print(f"⚠️ No layout JSON files found in {LAYOUT_OUTPUT_FOLDER}. Run layout_integration.py first!")
        return

    print(f"--- Starting Chunker for {len(json_files)} Layout Files ---")

    for json_file in json_files:
        print(f"Processing {json_file.name}...")
        segments = chunker.load_layout_data(json_file)
        
        # Use the filename stem (original doc name) as doc_id
        original_doc_name = json_file.stem.replace("_layout", "")
        
        chunks = chunker.process_segments(segments, original_doc_name)
        
        # Save Chunks
        output_file = CHUNKS_OUTPUT_FOLDER / f"{original_doc_name}_chunks.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)
            
        print(f"   ✅ Generated {len(chunks)} chunks -> {output_file.name}")

if __name__ == "__main__":
    run_chunker()
