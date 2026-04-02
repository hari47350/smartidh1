#!/usr/bin/env python3
"""
Batch process images at multiple angles (0°, 90°, 180°, 270°)
FOR TESTING PURPOSE ONLY
"""

import os
import sys
import cv2
import numpy as np
import requests
from pathlib import Path
from datetime import datetime
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def rotate_image(image_path, angle):
    """Rotate image by specified angle"""
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    if angle == 0:
        return img
    elif angle == 90:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif angle == 180:
        return cv2.rotate(img, cv2.ROTATE_180)
    elif angle == 270:
        return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    else:
        raise ValueError(f"Invalid angle: {angle}")

def process_image_at_angle(image_path, angle, api_url):
    """Process image at specific angle"""
    print(f"  Processing at {angle}°...")
    
    # Rotate image
    rotated_img = rotate_image(image_path, angle)
    
    # Save to temporary file
    temp_path = f"temp_rotated_{angle}.jpg"
    cv2.imwrite(temp_path, rotated_img)
    
    try:
        # Upload to API
        with open(temp_path, 'rb') as f:
            files = {'file': (os.path.basename(image_path), f, 'image/jpeg')}
            response = requests.post(api_url, files=files, timeout=60)
        
        if response.status_code == 200:
            return response.json()
        else:
            return {
                "error": f"HTTP {response.status_code}",
                "message": response.text
            }
    except Exception as e:
        return {
            "error": str(e)
        }
    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)

def format_result_text(angle, result):
    """Format result as readable text"""
    lines = []
    lines.append("=" * 80)
    lines.append(f"ROTATION: {angle}°")
    lines.append("=" * 80)
    lines.append("")
    
    # Basic info
    lines.append("BASIC INFORMATION:")
    lines.append(f"  Filename: {result.get('filename', 'N/A')}")
    lines.append(f"  Size: {result.get('size_bytes', 0)} bytes")
    lines.append(f"  Extension: {result.get('extension', 'N/A')}")
    lines.append(f"  Document Type: {result.get('document_type', 'N/A')}")
    lines.append(f"  Processing Status: {result.get('processing_status', 'N/A')}")
    lines.append("")
    
    # OCR Results
    lines.append("OCR RESULTS:")
    lines.append(f"  Phase Used: {result.get('phase_used', 'N/A')}")
    lines.append(f"  OCR Confidence: {result.get('ocr_confidence', 0):.2f}%")
    lines.append(f"  Quality Score: {result.get('quality_score', 0):.2f}")
    lines.append(f"  Pipeline Status: {result.get('pipeline_status', 'N/A')}")
    lines.append("")
    
    # Phase 0: Image Canonicalization
    lines.append("PHASE 0: IMAGE CANONICALIZATION:")
    lines.append(f"  Aspect Ratio: {result.get('aspect_ratio', 0):.4f}")
    lines.append(f"  Aspect Ratio Valid: {result.get('aspect_ratio_valid', False)}")
    lines.append(f"  Canonical Orientation Applied: {result.get('canonical_orientation_applied', False)}")
    lines.append(f"  EXIF Orientation Detected: {result.get('exif_orientation_detected', False)}")
    lines.append(f"  EXIF Orientation Value: {result.get('exif_orientation_value', 'N/A')}")
    lines.append(f"  EXIF Rotation Applied: {result.get('exif_rotation_applied', False)}")
    lines.append("")
    
    # Phase 1: Layout Validation
    lines.append("PHASE 1: LAYOUT VALIDATION:")
    lines.append(f"  Layout Validation Success: {result.get('layout_validation_success', False)}")
    lines.append(f"  Layout Geometry Valid: {result.get('layout_geometry_valid', False)}")
    lines.append(f"  Layout Corners Detected: {result.get('layout_corners_detected', False)}")
    lines.append(f"  Layout Photo Detected: {result.get('layout_photo_detected', False)}")
    lines.append("")
    
    # Phase 2: Zone OCR
    lines.append("PHASE 2: ZONE OCR:")
    lines.append(f"  Zone OCR Success: {result.get('zone_ocr_success', False)}")
    lines.append("")
    
    # Extracted Fields
    extracted_fields = []
    for key, value in result.items():
        if key.startswith('extracted_') and value:
            field_name = key.replace('extracted_', '').replace('_', ' ').title()
            extracted_fields.append(f"  {field_name}: {value}")
    
    if extracted_fields:
        lines.append("EXTRACTED FIELDS:")
        lines.extend(extracted_fields)
        lines.append("")
    
    # Extracted Text
    lines.append("EXTRACTED TEXT:")
    lines.append("-" * 80)
    extracted_text = result.get('extracted_text', '')
    if extracted_text:
        lines.append(extracted_text)
    else:
        lines.append("(No text extracted)")
    lines.append("-" * 80)
    lines.append("")
    
    # Errors/Warnings
    if result.get('pipeline_error'):
        lines.append("ERRORS:")
        lines.append(f"  {result['pipeline_error']}")
        lines.append("")
    
    if result.get('warnings'):
        lines.append("WARNINGS:")
        for warning in result['warnings']:
            lines.append(f"  - {warning}")
        lines.append("")
    
    return "\n".join(lines)

def process_all_images(input_folder, output_folder, api_url):
    """Process all images in folder at all angles"""
    input_path = Path(input_folder)
    output_path = Path(output_folder)
    output_path.mkdir(exist_ok=True)
    
    # Get all image files
    image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.bmp']
    image_files = [f for f in input_path.iterdir() 
                   if f.suffix.lower() in image_extensions]
    
    print(f"Found {len(image_files)} images to process")
    print(f"Output folder: {output_path}")
    print("=" * 80)
    
    angles = [0, 90, 180, 270]
    
    for idx, image_file in enumerate(image_files, 1):
        print(f"\n[{idx}/{len(image_files)}] Processing: {image_file.name}")
        
        # Create output file for this image
        output_file = output_path / f"{image_file.stem}_results.txt"
        
        all_results = []
        all_results.append("=" * 80)
        all_results.append(f"BATCH OCR PROCESSING RESULTS")
        all_results.append(f"Image: {image_file.name}")
        all_results.append(f"Processed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        all_results.append("=" * 80)
        all_results.append("")
        
        # Process at each angle
        for angle in angles:
            try:
                result = process_image_at_angle(str(image_file), angle, api_url)
                result_text = format_result_text(angle, result)
                all_results.append(result_text)
                print(f"    ✓ {angle}° completed (confidence: {result.get('ocr_confidence', 0):.1f}%)")
            except Exception as e:
                error_text = f"\n{'='*80}\nROTATION: {angle}°\n{'='*80}\nERROR: {str(e)}\n\n"
                all_results.append(error_text)
                print(f"    ✗ {angle}° failed: {str(e)}")
        
        # Save results to file
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("\n".join(all_results))
        
        print(f"  Results saved to: {output_file.name}")
    
    print("\n" + "=" * 80)
    print("BATCH PROCESSING COMPLETE!")
    print(f"Results saved to: {output_path}")
    print("=" * 80)

if __name__ == "__main__":
    # Configuration
    INPUT_FOLDER = r"C:\Users\admin\OneDrive\Desktop\vertical_images"
    OUTPUT_FOLDER = r"C:\Users\admin\OneDrive\Desktop\vertical_images\ocr_results"
    API_URL = "http://127.0.0.1:8000/documents/test-upload"
    
    print("=" * 80)
    print("BATCH IMAGE PROCESSING - MULTI-ANGLE OCR")
    print("FOR TESTING PURPOSE ONLY")
    print("=" * 80)
    print(f"Input Folder: {INPUT_FOLDER}")
    print(f"Output Folder: {OUTPUT_FOLDER}")
    print(f"API Endpoint: {API_URL}")
    print(f"Angles: 0°, 90°, 180°, 270°")
    print("=" * 80)
    
    try:
        process_all_images(INPUT_FOLDER, OUTPUT_FOLDER, API_URL)
    except Exception as e:
        print(f"\nFATAL ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
