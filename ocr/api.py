"""
api.py

FastAPI layer for your W5 OCR ingestion pipeline.

This API provides endpoints to:
- Upload a document (PDF or Image)
- Trigger background processing (Extraction + Post-processing)
- Retrieve a list of processed files
- Retrieve the content of a processed file
"""

import os
import shutil
import uuid
import json
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, BackgroundTasks, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any

# Import your worker functions
try:
    from ocr.layout_parser import run_extraction_pipeline
    from ocr.postprocess import run_postprocessing_pipeline
except ImportError:
    print("Could not import from ocr.*, trying relative import...")
    from layout_parser import run_extraction_pipeline
    from postprocess import run_postprocessing_pipeline


# --- Configuration ---
app = FastAPI(
    title="Hybrid OCR Ingestion API (W5)",
    description="Handles document ingestion, hybrid extraction, and post-processing.",
    version="1.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

# Define folders relative to this API script
SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_DIR = SCRIPT_DIR / "sample_input"
RAW_OUTPUT_DIR = SCRIPT_DIR / "sample_outputs_raw"
PROCESSED_OUTPUT_DIR = SCRIPT_DIR / "sample_outputs_processed" # <<< THIS IS THE FINAL FOLDER FOR W5

# Create them all
for d in [INPUT_DIR, RAW_OUTPUT_DIR, PROCESSED_OUTPUT_DIR]:
    os.makedirs(d, exist_ok=True)


# --- Response Models (for better /docs) ---

class FileListResponse(BaseModel):
    """Defines the expected response for the file list endpoint."""
    processed_files: List[str]
    
    class Config:
        schema_extra = {
            "example": {
                "processed_files": [
                    "some_file_structured.json",
                    "another_file_structured.json"
                ]
            }
        }

ProcessedFileResponse = List[Dict[str, Any]]


# ------------------------------------
# Background Worker Wrapper
# ------------------------------------
def process_file_background(saved_file_path: str):
    """Background task that runs the FULL W5 ingestion pipeline (Step 1 and 2)."""
    try:
        print(f"⚙️ [Worker] Starting background processing for: {saved_file_path}")
        
        # --- Step 1: Run Extraction (from layout_parser.py) ---
        raw_json_path = run_extraction_pipeline(
            file_path=saved_file_path,
            raw_output_folder=str(RAW_OUTPUT_DIR)
        )
        
        # --- Step 2: Run Post-processing (from postprocess.py) ---
        processed_json_path = run_postprocessing_pipeline(
            raw_json_path=raw_json_path,
            processed_output_folder=str(PROCESSED_OUTPUT_DIR)
        )
        
        if processed_json_path:
            print(f"✅ [Worker] Completed: {saved_file_path}")
        else:
             print(f"⚠️ [Worker] Completed with errors: {saved_file_path}")

    except Exception as e:
        print(f"❌ [Worker] Error in background worker for {saved_file_path}: {e}")
        pass


# -----------------------
# API Endpoints
# -----------------------

@app.get("/")
async def root():
    """Root endpoint to check service health."""
    return {"message": "Hybrid OCR Ingestion API (W5) is running 🚀"}


@app.post("/ingest/")
async def upload_and_ingest_file(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """
    Upload a document (PDF/Image) and trigger background ingestion.
    """
    try:
        allowed_exts = [".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tiff"]
        ext = Path(file.filename).suffix.lower()

        if ext not in allowed_exts:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

        unique_name = f"{uuid.uuid4().hex}_{file.filename}"
        save_path = INPUT_DIR / unique_name

        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        background_tasks.add_task(process_file_background, str(save_path))

        return {
            "message": "File uploaded successfully. Processing started in background.",
            "filename": file.filename,
            "stored_as": str(save_path),
            "status": "processing"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")


@app.get("/list-processed-files/", response_model=FileListResponse) 
async def list_processed_files():
    """Lists all files that have been processed and are in the final folder."""
    try:
        # <<< THIS IS THE FIX: It now looks in PROCESSED_OUTPUT_DIR
        files = [f for f in os.listdir(PROCESSED_OUTPUT_DIR) if f.lower().endswith('.json')]
        return {"processed_files": files} 
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/get-processed-file/{filename}", response_model=ProcessedFileResponse) 
async def get_processed_file(filename: str):
    """
    Retrieves the content of a single *final* processed JSON file.
    """
    # <<< THIS IS THE FIX: It now looks in PROCESSED_OUTPUT_DIR
    file_path = PROCESSED_OUTPUT_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found in final folder: {file_path}")
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data 
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading file: {e}")


# -----------------------
# Run with:
#   uvicorn ocr.api:app --reload --host 0.0.0.0 --port 8000
# -----------------------