#!/usr/bin/env python3
"""
Test the new OCR pipeline phases
"""

import os
import sys
import cv2
import numpy as np
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_pipeline():
    print("=== Testing OCR Pipeline ===")
    
    try:
        from ingestion.ocr_pipeline import process_image
        
        # Create a test image
        img = np.ones((200, 400, 3), dtype=np.uint8) * 255
        cv2.putText(img, "TEST DOCUMENT", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        cv2.putText(img, "PAN: ABCDE1234F", (50, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        # Save test image
        test_path = "test_pipeline_image.png"
        cv2.imwrite(test_path, img)
        
        # Process through pipeline
        result = process_image(test_path, document_type="pan")
        
        print(f"Pipeline result:")
        print(f"  - Status: {result.get('status')}")
        print(f"  - Phase used: {result.get('phase_used')}")
        print(f"  - Text length: {len(result.get('text', ''))}")
        print(f"  - Confidence: {result.get('confidence', 0):.1f}%")
        
        # Check phases
        if 'canonicalization' in result:
            canon = result['canonicalization']
            print(f"  - Canonicalization success: {canon.get('success')}")
            print(f"  - Aspect ratio: {canon.get('aspect_ratio', 0):.3f}")
            print(f"  - EXIF rotation applied: {canon.get('exif_result', {}).get('exif_rotation_applied', False)}")
        
        if 'layout_validation' in result:
            layout = result['layout_validation']
            print(f"  - Layout validation success: {layout.get('success')}")
            print(f"  - Geometry valid: {layout.get('geometry_valid')}")
            print(f"  - Photo detected: {layout.get('photo_detected')}")
        
        if 'zone_ocr' in result:
            zone = result['zone_ocr']
            print(f"  - Zone OCR success: {zone.get('success')}")
            print(f"  - Validated fields: {len(zone.get('validated_fields', {}))}")
        
        # Check extracted fields
        for key, value in result.items():
            if key.startswith('extracted_'):
                print(f"  - {key}: {value}")
        
        # Clean up
        if os.path.exists(test_path):
            os.remove(test_path)
        
        return result
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    test_pipeline()
