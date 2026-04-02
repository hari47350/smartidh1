# # ocr/paddleocr_text.py

# import os
# import sys
# import numpy as np
# from PIL import Image

# # Try to import PaddleOCR, provide fallback message if not available
# try:
#     from paddleocr import PaddleOCR
#     ocr = PaddleOCR(use_angle_cls=True, lang='en')
# except ImportError:
#     print("⚠️ PaddleOCR not installed. Install with: pip install paddleocr")
#     ocr = None

# # Ensure stdout handles UTF-8
# if hasattr(sys.stdout, 'reconfigure'):
#     sys.stdout.reconfigure(encoding='utf-8')

# # --- Configuration ---
# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# OUTPUT_FOLDER = os.path.join(SCRIPT_DIR, "..", "ingestion", "parsed_output")

# def extract_text_content(image_path: str, output_folder: str = None, max_size: int = 1920) -> str:
#     """
#     Extract text from an image using PaddleOCR.
    
#     Args:
#         image_path: Path to the image file
#         output_folder: Optional folder to save extracted text
#         max_size: Maximum image dimension for resizing
        
#     Returns:
#         Extracted text as a string
#     """
#     if ocr is None:
#         return ""
        
#     if output_folder is None:
#         output_folder = OUTPUT_FOLDER
        
#     os.makedirs(output_folder, exist_ok=True)
#     image_name = os.path.basename(image_path)
#     base_name, _ = os.path.splitext(image_name)
#     output_file_path = os.path.join(output_folder, f"{base_name}_extracted.txt")

#     try:
#         # 1. Resize Image if needed
#         with Image.open(image_path) as img:
#             width, height = img.size
#             if max(width, height) > max_size:
#                 scale = max_size / max(width, height)
#                 new_width = int(width * scale)
#                 new_height = int(height * scale)
#                 img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
#                 image_to_ocr = np.array(img)
#             else:
#                 image_to_ocr = image_path

#         print(f"🔎 Scanning: {image_name}...")
#         result = ocr.ocr(image_to_ocr)
        
#         extracted_lines = []

#         # 2. Universal Parsing Logic
#         if result:
#             first_item = result[0]

#             # CASE A: Dictionary Format
#             if isinstance(first_item, dict):
#                 texts = first_item.get('rec_texts', [])
#                 for text in texts:
#                     extracted_lines.append(text)

#             # CASE B: List Format (Standard)
#             elif isinstance(first_item, list):
#                 try:
#                     # Sort Top -> Bottom for natural reading order
#                     sorted_data = sorted(first_item, key=lambda x: x[0][0][1])
#                     for line in sorted_data:
#                         extracted_lines.append(line[1][0])
#                 except:
#                     # Fallback if sorting fails
#                     for line in first_item:
#                          if isinstance(line, list) and len(line) >= 2:
#                              extracted_lines.append(str(line[1][0]))
#             else:
#                 extracted_lines.append("(No text detected)")
#         else:
#             extracted_lines.append("(No text detected)")

#         # 3. Build full text
#         full_text = "\n".join(extracted_lines)
        
#         # 4. Optionally save to file
#         if output_folder:
#             with open(output_file_path, 'w', encoding='utf-8') as f:
#                 f.write(full_text)
#             print(f"✅ Saved Clean Text: {output_file_path}")

#         return full_text

#     except Exception as e:
#         print(f"❌ Error processing {image_name}: {e}")
#         return ""


# def extract_text_from_image_bytes(image_bytes: bytes, max_size: int = 1920) -> str:
#     """
#     Extract text from image bytes using PaddleOCR.
    
#     Args:
#         image_bytes: Raw image bytes
#         max_size: Maximum image dimension for resizing
        
#     Returns:
#         Extracted text as a string
#     """
#     if ocr is None:
#         return ""
        
#     try:
#         from io import BytesIO
#         img = Image.open(BytesIO(image_bytes))
        
#         width, height = img.size
#         if max(width, height) > max_size:
#             scale = max_size / max(width, height)
#             new_width = int(width * scale)
#             new_height = int(height * scale)
#             img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
#         image_array = np.array(img)
#         result = ocr.ocr(image_array)
        
#         extracted_lines = []
#         if result and result[0]:
#             first_item = result[0]
#             if isinstance(first_item, list):
#                 try:
#                     sorted_data = sorted(first_item, key=lambda x: x[0][0][1])
#                     for line in sorted_data:
#                         extracted_lines.append(line[1][0])
#                 except:
#                     for line in first_item:
#                         if isinstance(line, list) and len(line) >= 2:
#                             extracted_lines.append(str(line[1][0]))
        
#         return "\n".join(extracted_lines)
        
#     except Exception as e:
#         print(f"❌ PaddleOCR error: {e}")
#         return ""


# # --- Main execution ---
# def main():
#     INPUT_FOLDER = os.path.join(SCRIPT_DIR, "sample_input")
#     if not os.path.exists(INPUT_FOLDER):
#         print(f"⚠️ Input folder not found: {INPUT_FOLDER}")
#         return
#     found_images = [f for f in os.listdir(INPUT_FOLDER) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
#     for img in found_images:
#         extract_text_content(os.path.join(INPUT_FOLDER, img), OUTPUT_FOLDER)

# if __name__ == "__main__":
#     main()

"""
This script performs Optical Character Recognition (OCR) on images in a specified
input folder using the PaddleOCR library. It processes each image to extract
all text, bounding boxes, and confidence scores, and then saves this raw OCR
data to a JSON file in a designated output folder.
 
The script is designed to be self-contained and easy to use. It automatically
locates the input and output folders relative to its own location. It can also
handle large images by resizing them before processing to optimize performance
and memory usage.
 
Author: [Your Name or Organization]
Date: [Current Date]
"""
 
import os
import sys
import json
import numpy as np
from paddleocr import PaddleOCR
from PIL import Image
 
# Ensure stdout handles UTF-8 (important for Indian docs)
sys.stdout.reconfigure(encoding='utf-8')
 
# --- Configuration ---
# Get the absolute path of the directory where the script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
 
# Define input and output folders relative to the script's directory
INPUT_FOLDER = os.path.join(SCRIPT_DIR, "sample_input")
OUTPUT_FOLDER = os.path.join(SCRIPT_DIR, "sample_outputs_raw")
 
# --- Step 1: Create OCR object ---
# This object is created once to load the model and its dependencies into memory.
ocr = PaddleOCR(use_textline_orientation=True, lang='en')
 
def process_image_for_raw_data(image_path: str, output_folder: str, max_size: int = 1920) -> None:
    """
    Processes a single image, extracts all text and bounding boxes, and saves
    the raw OCR results to a JSON file.
 
    This function first checks the image size and resizes it if it exceeds the
    `max_size` to prevent memory issues and improve processing speed. It then
    uses the pre-initialized PaddleOCR object to predict the text and its
    associated metadata. The raw output is post-processed into a clean,
    structured list of dictionaries, which is then saved as a JSON file.
 
    Args:
        image_path (str): The absolute or relative path to the image file.
        output_folder (str): The folder where the JSON output will be saved.
        max_size (int, optional): The maximum dimension (width or height)
            for image resizing. Defaults to 1920 pixels.
    """
    # Create the output folder if it does not exist
    os.makedirs(output_folder, exist_ok=True)
 
    image_name = os.path.basename(image_path)
    base_name, _ = os.path.splitext(image_name)
    output_file_path = os.path.join(output_folder, f"{base_name}.json")
 
    try:
        # Resize large images and convert to NumPy array for OCR
        with Image.open(image_path) as img:
            width, height = img.size
            if max(width, height) > max_size:
                print(f"  Resizing image {image_name} from {width}x{height}...")
                scale = max_size / max(width, height)
                new_width = int(width * scale)
                new_height = int(height * scale)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                image_to_ocr = np.array(img)
            else:
                image_to_ocr = image_path
 
        print(f"🔎 Running OCR on: {image_name}")
        raw_result = ocr.predict(image_to_ocr)
 
        # Post-process the raw output for a clean list of dictionaries
        ocr_data = []
        if raw_result and len(raw_result) > 0 and raw_result[0] is not None:
            rec_texts = raw_result[0].get('rec_texts', [])
            rec_scores = raw_result[0].get('rec_scores', [])
            rec_polys = raw_result[0].get('rec_polys', [])
 
            for i in range(len(rec_texts)):
                ocr_data.append({
                    "text": rec_texts[i],
                    "confidence": rec_scores[i] if i < len(rec_scores) else 0.0,
                    "bbox": rec_polys[i].tolist() if i < len(rec_polys) else []
                })
 
        # Save the raw OCR data to a JSON file
        with open(output_file_path, 'w', encoding='utf-8') as f:
            json.dump(ocr_data, f, indent=2, ensure_ascii=False)
 
        # Print a summary
        avg_conf = (sum(item['confidence'] for item in ocr_data) / len(ocr_data)) if ocr_data else 0
        print(f"✅ Processed {image_name} → {output_file_path}")
        print(f"  Text blocks found: {len(ocr_data)} | Avg confidence: {avg_conf:.2%}")
 
    except Exception as e:
        print(f"❌ Failed to process {image_name}. Error: {repr(e)}")
 
# --- Main execution block ---
def main():
    """
    Main function to drive the OCR process.
 
    This function serves as the entry point of the script. It verifies the
    existence of the input folder, lists all valid image files, and then
    iterates through them, calling `process_image_for_raw_data` for each one.
    It provides clear, user-friendly feedback on the process, including
    error messages for missing folders or images.
    """
    # Check if the input folder exists before proceeding
    if not os.path.exists(INPUT_FOLDER):
        print(f"❌ ERROR: The input folder '{INPUT_FOLDER}' was not found.")
        print("Please make sure the 'sample_input' folder is in the same directory as the script.")
        sys.exit(1)
 
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    print(f"Looking for images in: {INPUT_FOLDER}")
 
    image_extensions = ['.png', '.jpg', '.jpeg', '.bmp', '.tiff']
    found_images = [
        f for f in os.listdir(INPUT_FOLDER)
        if os.path.isfile(os.path.join(INPUT_FOLDER, f)) and any(f.lower().endswith(ext) for ext in image_extensions)
    ]
 
    print(f"Found {len(found_images)} images: {found_images}")
 
    if not found_images:
        print("❌ ERROR: No images found in", INPUT_FOLDER)
        sys.exit(1)
 
    for image_name in found_images:
        image_path = os.path.join(INPUT_FOLDER, image_name)
        process_image_for_raw_data(image_path, OUTPUT_FOLDER)
 
if __name__ == "__main__":
    main()