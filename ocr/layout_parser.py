"""
Hybrid PDF and Image Extraction Script (Refactored for API)

This script intelligently handles both digital and scanned PDFs,
plus standalone images, to build a robust extraction pipeline.

It can be:
1. Imported as a module by api.py (using run_extraction_pipeline)
2. Run as a standalone script (using main)
"""

import os
import sys
import json
import numpy as np
from PIL import Image, UnidentifiedImageError
from paddleocr import PaddleOCR
import pdfplumber
from pdf2image import convert_from_path

# --- Configuration ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_FOLDER = os.path.join(SCRIPT_DIR, "sample_input")
OUTPUT_FOLDER = os.path.join(SCRIPT_DIR, "sample_outputs_raw")

# --- Ensure stdout handles UTF-8 ---
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

# --- Step 1: Initialize OCR model (Globally) ---
print("Initializing PaddleOCR model...")
try:
    # 'hi' loads the multilingual model (incl. English, Hindi, Tamil, Telugu, etc.)
    ocr_model = PaddleOCR(use_textline_orientation=True, lang='hi')
    print("PaddleOCR model initialized successfully.")
except Exception as e:
    print(f"CRITICAL ERROR: Failed to initialize PaddleOCR model. Details: {e}")
    ocr_model = None # Set to None so other functions can check

# --- Helper Functions (Moved to top level for import) ---

def extract_text_from_pdfplumber(page: pdfplumber.page.Page) -> list:
    """Extracts structured text lines from a single PDF page using pdfplumber."""
    structured_data = []
    try:
        text_lines = page.extract_text_lines(x_tolerance=3, y_tolerance=3) or []
        for line in text_lines:
            structured_data.append({
                "type": "Text_Line",
                "bbox": [float(line['x0']), float(line['top']), float(line['x1']), float(line['bottom'])],
                "content": line['text'].strip(),
                "extraction_method": "pdfplumber_text_line"
            })
    except Exception as e:
        print(f"Warning: Failed to extract text lines from PDF page. Error: {e}")
    return structured_data

def extract_tables_from_pdfplumber(page: pdfplumber.page.Page) -> list:
    """Extracts tables from a single PDF page using pdfplumber."""
    structured_data = []
    try:
        table_settings = {"vertical_strategy": "lines", "horizontal_strategy": "lines"}
        tables = page.extract_tables(table_settings) or []
        for table in tables:
            structured_data.append({
                "type": "Table",
                "bbox": [0.0, 0.0, float(page.width), float(page.height)], # Page BBox
                "content": table,
                "extraction_method": "pdfplumber_table"
            })
    except Exception as e:
        print(f"Warning: Failed to extract tables from PDF page. Error: {e}")
    return structured_data

def extract_data_from_image_ocr(image_input, source_name: str) -> list:
    """
    Performs OCR on a single image (from file path or PIL object) using PaddleOCR.
    This function is now based on the user's working `paddleocr_poc.py` logic.
    """
    global ocr_model
    if ocr_model is None:
        print("Error: OCR model is not initialized. Skipping OCR.")
        return []

    structured_data = []
    image_np = None
    
    MAX_DIMENSION = 3000 # Max dimension for resizing

    try:
        pil_image = None
        if isinstance(image_input, str):
            pil_image = Image.open(image_input)
        elif isinstance(image_input, np.ndarray):
            # Convert np.array (from pdf2image) back to PIL for consistent resizing
            pil_image = Image.fromarray(image_input.astype('uint8'), 'RGB')
        else:
            print(f"Error: Invalid image input type for {source_name}")
            return []

        # --- Resizing Logic (from layout_parser, good practice) ---
        if pil_image.width > MAX_DIMENSION or pil_image.height > MAX_DIMENSION:
            print(f"  > Image is massive ({pil_image.width}x{pil_image.height}). Resizing...")
            pil_image.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)
            print(f"  > Resized to {pil_image.width}x{pil_image.height}.")
        
        image_np = np.array(pil_image.convert("RGB"))
            
    except Exception as e:
        print(f"Error: Failed to open/resize image {source_name}. Details: {e}")
        return []

    print(f"  > Running OCR on: {source_name}")
    try:
        # --- CRITICAL CHANGE: Use .predict() as per user's working script ---
        raw_result = ocr_model.predict(image_np)
    except Exception as e:
        print(f"  > Error: PaddleOCR failed on {source_name}. Details: {e}")
        return []

    # --- CRITICAL CHANGE: Parse using the user's working dictionary method ---
    if not raw_result or len(raw_result) == 0 or raw_result[0] is None:
         print(f"  > Warning: No OCR results found for {source_name}")
         return []
         
    try:
        # Check if raw_result[0] is a dict (from .predict())
        if isinstance(raw_result[0], dict):
            # This is the user's .predict() logic
            rec_texts = raw_result[0].get('rec_texts', [])
            rec_scores = raw_result[0].get('rec_scores', [])
            rec_polys = raw_result[0].get('rec_polys', [])
    
            for i in range(len(rec_texts)):
                # Standardize the output format for postprocess.py
                structured_data.append({
                    "type": "Text_Line",
                    "bbox": rec_polys[i].tolist() if i < len(rec_polys) else [],
                    "content": rec_texts[i],
                    "confidence": rec_scores[i] if i < len(rec_scores) else 0.0,
                    "extraction_method": "PaddleOCR_predict"
                })
        
        # Fallback for older .ocr() method, just in case
        elif isinstance(raw_result[0], list):
            print("  > Warning: Using legacy .ocr() result parsing.")
            for block_data in raw_result[0]:
                bbox_coords = block_data[0]
                text, confidence = block_data[1]
                min_x = min(p[0] for p in bbox_coords)
                min_y = min(p[1] for p in bbox_coords)
                max_x = max(p[0] for p in bbox_coords)
                max_y = max(p[1] for p in bbox_coords)
                
                structured_data.append({
                    "type": "Text_Line",
                    "bbox": [float(min_x), float(min_y), float(max_x), float(max_y)],
                    "content": text.strip(),
                    "confidence": float(confidence),
                    "extraction_method": "PaddleOCR_ocr"
                })
        else:
            print(f"  > Warning: Unknown OCR result format for {source_name}")
            
    except Exception as e:
        print(f"  > Warning: Failed to process OCR results for {source_name}. Details: {e}")
        
    return structured_data


# --- Main Pipeline Function (for API) ---

def run_extraction_pipeline(file_path: str, raw_output_folder: str) -> str:
    """
    Runs the Step 1 Hybrid Extraction on a single file.
    Saves the raw JSON and returns its path.
    """
    file_name = os.path.basename(file_path)
    base_name, ext = os.path.splitext(file_name)
    output_file_path = os.path.join(raw_output_folder, f"{base_name}_structured.json")

    print(f"\n--- [Worker] Running Extraction: {file_name} ---")

    try:
        full_document_data = []
        is_processed = False
        width, height = 0, 0

        if ext.lower() == '.pdf':
            try:
                with pdfplumber.open(file_path) as pdf:
                    if not pdf.pages:
                        print(f"Warning: Empty PDF detected: {file_name}. Skipping.")
                        return None

                    pdf_images = None
                    for page_num, page in enumerate(pdf.pages):
                        print(f"  > Analyzing PDF Page {page_num + 1}/{len(pdf.pages)}...")
                        page_content = []
                        digital_text_lines = extract_text_from_pdfplumber(page)
                        total_digital_text = "".join([line['content'] for line in digital_text_lines])
                        
                        if len(total_digital_text.strip()) < 20: # Fallback to OCR
                            print(f"  > No digital text found. Switching to OCR mode...")
                            if pdf_images is None:
                                print(f"  > Converting all PDF pages to images (DPI=300)...")
                                try:
                                    pdf_images = convert_from_path(file_path, dpi=300)
                                except Exception as e:
                                    print(f"  > Error: Failed to convert PDF to images. Is Poppler installed? {e}")
                                    break
                            
                            if pdf_images and page_num < len(pdf_images):
                                pil_image = pdf_images[page_num].convert("RGB")
                                image_np = np.array(pil_image)
                                page_source_name = f"{file_name} (page {page_num + 1})"
                                page_content = extract_data_from_image_ocr(image_np, source_name=page_source_name)
                        else:
                            print(f"  > Found digital text. Using pdfplumber.")
                            page_content.extend(digital_text_lines)
                        
                        page_content.extend(extract_tables_from_pdfplumber(page))

                        full_document_data.append({
                            "page_number": page_num + 1,
                            "page_width": float(page.width),
                            "page_height": float(page.height),
                            "page_data": page_content
                        })
                    is_processed = True
                    
            except Exception as e:
                print(f"Error: Failed to process PDF {file_name}. Details: {e}")
                return None

        elif ext.lower() in ['.png', '.jpg', '.jpeg', '.bmp', '.tiff']:
            try:
                # Get width/height *before* sending to OCR
                try:
                    with Image.open(file_path) as img:
                        width, height = img.size
                except Exception:
                    pass 
                
                # Pass the *path* to the OCR function, it will handle opening/resizing
                page_data = extract_data_from_image_ocr(file_path, source_name=file_name)
                
                full_document_data.append({
                    "page_number": 1,
                    "page_width": float(width),
                    "page_height": float(height),
                    "page_data": page_data
                })
                is_processed = True
            except Exception as e:
                print(f"Error: Image processing failed for {file_name}. Details: {e}")
                return None
        else:
            print(f"Skipping unsupported format: {ext}")
            return None

        if is_processed:
            try:
                # Redundantly create the output folder *just in case*
                os.makedirs(raw_output_folder, exist_ok=True)
                
                with open(output_file_path, 'w', encoding='utf-8') as f:
                    json.dump(full_document_data, f, indent=2, ensure_ascii=False)
                print(f"  > Successfully created raw data: {output_file_path}")
                return output_file_path
            except Exception as e:
                print(f"Error: Failed to write raw JSON output for {file_name}. Details: {e}")
                return None

    except Exception as e:
        print(f"Top-level error while processing {file_name}: {repr(e)}")
        return None

# --- Main execution block (for standalone script) ---
def main():
    """
    Main driver function for batch processing documents from the command line.
    """
    if not os.path.exists(INPUT_FOLDER):
        print(f"ERROR: Input folder '{INPUT_FOLDER}' not found.")
        print("Please create a folder named 'sample_input' with your documents.")
        sys.exit(1)

    try:
        os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    except Exception as e:
        print(f"ERROR: Failed to create output folder '{OUTPUT_FOLDER}'. Details: {e}")
        sys.exit(1)

    print(f"Extraction process started. Reading from: {INPUT_FOLDER}")

    supported_extensions = ['.pdf', '.png', '.jpg', '.jpeg', '.bmp', '.tiff']

    try:
        all_files = os.listdir(INPUT_FOLDER)
    except Exception as e:
        print(f"ERROR: Unable to list files in input folder. Details: {e}")
        sys.exit(1)

    found_documents = [
        f for f in all_files
        if os.path.isfile(os.path.join(INPUT_FOLDER, f)) and any(f.lower().endswith(ext) for ext in supported_extensions)
    ]

    print(f"Found {len(found_documents)} supported documents: {found_documents}")

    if not found_documents:
        print("ERROR: No supported files found in the input folder.")
        sys.exit(1)

    for doc_name in found_documents:
        doc_path = os.path.join(INPUT_FOLDER, doc_name)
        try:
            # Use the main pipeline function
            run_extraction_pipeline(doc_path, OUTPUT_FOLDER)
        except Exception as e:
            print(f"Unhandled error while processing {doc_name}: {repr(e)}")

    print("\nExtraction process completed.")

if __name__ == "__main__":
    main()

    