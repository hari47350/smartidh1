#!/usr/bin/env python3
"""
Simple test to verify orientation detection is working
"""

import os
import sys
import cv2
import numpy as np
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_orientation_directly():
    """Test orientation detection directly"""
    print("=== Testing Orientation Detection Directly ===")
    
    try:
        from ingestion.ocr_pipeline.orientation import OrientationDetector
        from ingestion.ocr_pipeline.config import OCRConfig
        
        # Create config
        config = OCRConfig()
        print(f"Config loaded:")
        print(f"  - Orientation enabled: {config.enable_orientation_detection}")
        print(f"  - Feature flag: {config.feature_flag}")
        
        # Force reload to get latest .env
        from dotenv import load_dotenv
        load_dotenv()
        config = OCRConfig()
        print(f"After reload:")
        print(f"  - Feature flag: {config.feature_flag}")
        
        # Create detector
        detector = OrientationDetector(config)
        print(f"Detector initialized: {detector.enabled}")
        
        # Create a test image
        img = np.ones((200, 400, 3), dtype=np.uint8) * 255
        cv2.putText(img, "TEST TEXT", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        
        # Save test image
        test_path = "test_orientation.png"
        cv2.imwrite(test_path, img)
        
        # Test orientation detection
        result = detector.detect_and_correct(test_path, "test_123")
        
        print(f"\nDetection result:")
        print(f"  - Success: {result['success']}")
        print(f"  - Angle: {result['angle_detected']}°")
        print(f"  - Confidence: {result['confidence']:.1f}%")
        print(f"  - Rotated: {result['rotated']}")
        print(f"  - Original: {result['original_path']}")
        print(f"  - Corrected: {result['corrected_path']}")
        
        # Clean up
        if os.path.exists(test_path):
            os.remove(test_path)
        
        return result
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

def test_pipeline_integration():
    """Test orientation detection through pipeline"""
    print("\n=== Testing Pipeline Integration ===")
    
    try:
        from ingestion.ocr_pipeline import process_image
        
        # Create a test image
        img = np.ones((200, 400, 3), dtype=np.uint8) * 255
        cv2.putText(img, "TEST DOCUMENT", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        cv2.putText(img, "Aadhaar: 1234 5678", (50, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        # Save test image
        test_path = "test_pipeline.png"
        cv2.imwrite(test_path, img)
        
        # Process through pipeline
        result = process_image(test_path, document_type="id_card")
        
        print(f"Pipeline result:")
        print(f"  - Status: {result.get('status')}")
        print(f"  - Phase used: {result.get('phase_used')}")
        print(f"  - Text length: {len(result.get('text', ''))}")
        
        if 'orientation' in result:
            orient = result['orientation']
            print(f"  - Orientation angle: {orient['angle_detected']}°")
            print(f"  - Orientation confidence: {orient['confidence']:.1f}%")
            print(f"  - Orientation rotated: {orient['rotated']}")
        else:
            print("  - No orientation data found!")
        
        # Clean up
        if os.path.exists(test_path):
            os.remove(test_path)
        
        return result
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

def test_api_endpoint():
    """Test the API endpoint directly"""
    print("\n=== Testing API Endpoint ===")
    
    try:
        import requests
        
        # Create a test image
        img = np.ones((200, 400, 3), dtype=np.uint8) * 255
        cv2.putText(img, "API TEST", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        
        # Save test image
        test_path = "test_api.png"
        cv2.imwrite(test_path, img)
        
        # Send to API
        with open(test_path, 'rb') as f:
            files = {'file': f}
            response = requests.post('http://127.0.0.1:8000/documents/test-upload', files=files)
        
        if response.status_code == 200:
            data = response.json()
            print(f"API Response:")
            print(f"  - Status: {response.status_code}")
            print(f"  - Has orientation_applied: {'orientation_applied' in data}")
            print(f"  - Has orientation_note: {'orientation_note' in data}")
            
            if 'orientation_applied' in data:
                print(f"  - Orientation applied: {data['orientation_applied']}")
                print(f"  - Orientation note: {data.get('orientation_note', 'N/A')}")
            else:
                print("  - No orientation data in response!")
                
            # Show full response for debugging
            print(f"\nFull response keys: {list(data.keys())}")
        else:
            print(f"API Error: {response.status_code}")
            print(f"Response: {response.text}")
        
        # Clean up
        if os.path.exists(test_path):
            os.remove(test_path)
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("Orientation Detection Test Suite")
    print("=" * 50)
    
    # Test 1: Direct orientation detection
    test_orientation_directly()
    
    # Test 2: Pipeline integration
    test_pipeline_integration()
    
    # Test 3: API endpoint
    test_api_endpoint()
    
    print("\n" + "=" * 50)
    print("Test completed!")
