# speech/transcript_integration.py

"""
Speech Transcript Integration (Batch Processor)

This module handles the post-processing of audio transcripts.
It iterates through a 'sample_audios' folder and processes every file.
"""

import os
import json

# -----------------------------------------------------------
# Import the STT wrapper
# -----------------------------------------------------------
try:
    from .stt_wrapper import transcribe_audio_groq
except (ImportError, ModuleNotFoundError) as e:
    print(f"❌ CRITICAL: Could not import 'stt_wrapper'. Error: {e}")
    transcribe_audio_groq = None


# --- Configuration ---
TRANSCRIPT_CHUNK_SIZE = 500
TRANSCRIPT_OVERLAP = 50


def chunk_text(text: str, chunk_size: int = TRANSCRIPT_CHUNK_SIZE, overlap: int = TRANSCRIPT_OVERLAP) -> list:
    """Splits a long text string into overlapping chunks based on word boundaries."""
    if not text:
        return []
    chunks = []
    start = 0
    text_len = len(text)
    
    while start < text_len:
        end = min(start + chunk_size, text_len)
        
        # Ensure we don't cut off a word if not at the very end of the text
        if end < text_len:
            last_space = text.rfind(' ', start, end)
            if last_space != -1 and last_space > start:
                end = last_space
        
        chunk = text[start:end].strip()
        
        if chunk:
            chunks.append(chunk)
        
        # Advance the start position by (chunk_size - overlap)
        start += (end - start) - overlap
        if start < 0:
             start = end - overlap
        if start >= text_len:
            break
            
    # Add the last bit if it was cut off without overlap logic applying correctly
    if text_len > 0 and not chunks:
        chunks.append(text.strip()) 
        
    return chunks


def process_transcript(transcript_text: str, source_filename: str, output_folder: str) -> str:
    """Chunks the text and formats it into a structured JSON file."""
    if not transcript_text:
        return None

    # 1. Chunk the text
    text_chunks = chunk_text(transcript_text)

    # 2. Create structured JSON data
    paragraphs = []
    for i, chunk in enumerate(text_chunks):
        paragraphs.append({
            "text": chunk,
            "bbox": [0, 0, 0, 0], 
            "confidence": 1.0, 
            "segment_index": i
        })

    display_name = os.path.basename(source_filename)

    structured_data = [{
        "page_number": 1,
        "source_type": "audio",
        "source_file": display_name,
        "related_doc_id": None,
        "paragraphs": paragraphs
    }]

    # Save output
    os.makedirs(output_folder, exist_ok=True)
    base_name = os.path.splitext(display_name)[0]
    output_filename = f"{base_name}_structured.json"
    output_path = os.path.join(output_folder, output_filename)

    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(structured_data, f, indent=2, ensure_ascii=False)
        return output_path
    except Exception as e:
        print(f"  > ❌ Error saving JSON: {e}")
        return None


# --- BATCH PROCESSING MAIN ---
if __name__ == "__main__":

    if not callable(transcribe_audio_groq):
        print("❌ STT wrapper unavailable. Check Groq client setup and imports. Exiting.")
        exit()

    current_script_dir = os.path.dirname(os.path.abspath(__file__))

    input_dir = os.path.join(current_script_dir, "..", "sample_audios")
    output_dir = os.path.join(current_script_dir, "..", "extracted_audios")

    if not os.path.exists(input_dir):
        os.makedirs(input_dir)
        print(f"📁 Created input folder: {input_dir}")
        print("⚠ Put audio files there and run again.")
        exit()

    os.makedirs(output_dir, exist_ok=True)

    print("--- 🚀 STARTING BATCH AUDIO PIPELINE ---")
    print(f"📂 Reading from: {input_dir}")
    print(f"💾 Saving to:   {output_dir}")
    print("-" * 40)

    valid_exts = ('.mp3', '.wav', '.m4a', '.ogg', '.flac')
    audio_files = [f for f in os.listdir(input_dir) if f.lower().endswith(valid_exts)]

    if not audio_files:
        print("❌ No audio files found.")
        exit()

    print(f"Found {len(audio_files)} files. Processing...\n")

    for filename in audio_files:
        file_path = os.path.join(input_dir, filename)
        print(f"▶  Processing: {filename}")

        raw_text = transcribe_audio_groq(file_path)

        if raw_text:
            result_path = process_transcript(raw_text, file_path, output_dir)
            if result_path:
                print(f"    ✅ Saved: {os.path.basename(result_path)}")
            else:
                print("    ❌ Structuring failed.")
        else:
            print("    ❌ Transcription failed.")

        print("-" * 20)

    print("\n🎉 Batch processing complete.")
