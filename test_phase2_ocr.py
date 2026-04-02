#!/usr/bin/env python3
"""
Test script for Phase 2: Document-Aware OCR

Tests ROI detection, document-specific processing, and field extraction.
"""

import os
import sys
import time
import json
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ingestion.ocr_pipeline import process_image, config
from ingestion.ocr_pipeline.document_ocr import DocumentAwareOCR


def test_document_ocr():
    """Test document-aware OCR with ROI"""
    print("\n=== Testing Document-Aware OCR ===")
    
    test_image = "test_data/sample_aadhaar.jpg"
    document_type = "id_card"
    
    if not os.path.exists(test_image):
        print(f"Test image not found: {test_image}")
        print("Please add sample images to test_data/ directory")
        return
    
    # Initialize document OCR
    ocr = DocumentAwareOCR(config)
    
    # Process with document-aware OCR
    print(f"Processing {test_image} as {document_type}")
    start_time = time.time()
    result = ocr.extract(test_image, document_type)
    elapsed = time.time() - start_time
    
    print(f"\nResults:")
    print(f"Processing time: {elapsed:.2f}s")
    print(f"Text length: {len(result.get('text', ''))} characters")
    print(f"Overall confidence: {result.get('confidence', 0):.1f}")
    print(f"Field confidence: {result.get('field_confidence', 0):.1f}")
    print(f"ROI count: {result.get('roi_count', 0)}")
    
    if result.get('fields'):
        print(f"\nExtracted fields:")
        for field_name, field_data in result['fields'].items():
            value = field_data.get('value', '')
            confidence = field_data.get('confidence', 0)
            validation = field_data.get('validation', {})
            print(f"  {field_name}:")
            print(f"    Value: {value}")
            print(f"    Confidence: {confidence:.1f}")
            print(f"    Validation: {validation.get('status', 'unknown')}")
            if validation.get('reason'):
                print(f"    Reason: {validation['reason']}")
    
    if result.get('error'):
        print(f"\nError: {result['error']}")


def test_roi_visualization():
    """Test ROI visualization"""
    print("\n=== Testing ROI Visualization ===")
    
    test_image = "test_data/sample_aadhaar.jpg"
    document_type = "id_card"
    
    if not os.path.exists(test_image):
        print(f"Test image not found: {test_image}")
        return
    
    ocr = DocumentAwareOCR(config)
    
    # Get visualization
    vis_img = ocr.get_roi_visualization(test_image, document_type)
    
    if vis_img is not None:
        # Save visualization
        output_path = "test_data/roi_visualization.jpg"
        import cv2
        cv2.imwrite(output_path, vis_img)
        print(f"ROI visualization saved to: {output_path}")
        print("Green boxes show detected regions of interest")
    else:
        print("Failed to generate ROI visualization")


def test_document_type_detection():
    """Test automatic document type detection"""
    print("\n=== Testing Document Type Detection ===")
    
    test_images = [
        ("test_data/sample_aadhaar.jpg", "id_card"),
        ("test_data/sample_passport.jpg", "passport"),
        ("test_data/sample_warranty.jpg", "warranty_document")
    ]
    
    ocr = DocumentAwareOCR(config)
    
    for image_path, expected_type in test_images:
        if not os.path.exists(image_path):
            print(f"Skipping {image_path} (not found)")
            continue
        
        detected_type = ocr.detect_document_type(image_path)
        print(f"\nImage: {os.path.basename(image_path)}")
        print(f"Expected: {expected_type}")
        print(f"Detected: {detected_type}")
        print(f"Match: {'✓' if detected_type == expected_type else '✗'}")


def test_full_pipeline_phase2():
    """Test full pipeline with Phase 2 enabled"""
    print("\n=== Testing Full Pipeline with Phase 2 ===")
    
    test_images = [
        ("test_data/sample_aadhaar.jpg", "id_card"),
        ("test_data/sample_passport.jpg", "passport"),
        ("test_data/sample_warranty.jpg", "warranty_document")
    ]
    
    print(f"Enabled phases: {config.enabled_phases}")
    print(f"Phase 2 ROI detection: {config.phase_2_roi_detection}")
    
    for image_path, document_type in test_images:
        if not os.path.exists(image_path):
            print(f"\nSkipping {image_path} (not found)")
            continue
        
        print(f"\n--- Processing {os.path.basename(image_path)} ---")
        
        # Process with full pipeline
        start_time = time.time()
        result = process_image(image_path, document_type=document_type)
        elapsed = time.time() - start_time
        
        print(f"Status: {result['status']}")
        print(f"Phase used: {result.get('phase_used')}")
        print(f"Total time: {elapsed:.2f}s")
        print(f"Confidence: {result.get('confidence', 0):.1f}")
        
        if result.get('roi_count'):
            print(f"ROIs processed: {result['roi_count']}")
        
        # Show processing time breakdown
        if result.get('processing_time'):
            print("\nProcessing time breakdown:")
            for phase, time_taken in result['processing_time'].items():
                print(f"  {phase}: {time_taken:.2f}s")
        
        # Show extracted fields
        if result.get('fields'):
            print(f"\nExtracted fields ({len(result['fields'])}):")
            for field_name, field_data in result['fields'].items():
                value = field_data.get('value', '')
                confidence = field_data.get('confidence', 0)
                print(f"  {field_name}: {value} (conf: {confidence:.1f})")
        
        # Show validation results
        if result.get('validation'):
            validation = result['validation']
            print(f"\nValidation:")
            print(f"  Status: {validation['status']}")
            print(f"  Valid fields: {validation['valid_fields']}/{validation['total_fields']}")
            print(f"  Overall confidence: {validation['overall_confidence']:.1f}")


def test_phase_comparison():
    """Compare Phase 1 vs Phase 2 results"""
    print("\n=== Comparing Phase 1 vs Phase 2 ===")
    
    test_image = "test_data/sample_aadhaar.jpg"
    document_type = "id_card"
    
    if not os.path.exists(test_image):
        print(f"Test image not found: {test_image}")
        return
    
    # Test with only Phase 1
    print("\n--- Phase 1 Only ---")
    config.enabled_phases = [0, 1]
    result1 = process_image(test_image, document_type=document_type)
    
    print(f"Phase used: {result1.get('phase_used')}")
    print(f"Confidence: {result1.get('confidence', 0):.1f}")
    print(f"Text length: {len(result1.get('text', ''))}")
    print(f"Fields extracted: {len(result1.get('fields', {}))}")
    
    # Test with Phase 1 + 2
    print("\n--- Phase 1 + 2 ---")
    config.enabled_phases = [0, 1, 2]
    result2 = process_image(test_image, document_type=document_type)
    
    print(f"Phase used: {result2.get('phase_used')}")
    print(f"Confidence: {result2.get('confidence', 0):.1f}")
    print(f"Text length: {len(result2.get('text', ''))}")
    print(f"Fields extracted: {len(result2.get('fields', {}))}")
    print(f"ROIs processed: {result2.get('roi_count', 0)}")
    
    # Compare results
    print("\n--- Comparison ---")
    confidence_improvement = result2.get('confidence', 0) - result1.get('confidence', 0)
    print(f"Confidence improvement: {confidence_improvement:+.1f}")
    
    if result2.get('phase_used') == 2:
        print("✓ Phase 2 was used for better extraction")
    else:
        print("Phase 1 was sufficient")
    
    # Show field differences
    fields1 = set(result1.get('fields', {}).keys())
    fields2 = set(result2.get('fields', {}).keys())
    
    if fields2 - fields1:
        print(f"Additional fields in Phase 2: {fields2 - fields1}")
    
    # Restore original config
    config.enabled_phases = [0, 1, 2]


def main():
    """Main test function"""
    print("Phase 2: Document-Aware OCR Test Suite")
    print("=" * 50)
    
    # Check if test data exists
    if not os.path.exists("test_data"):
        print("\nCreating test_data directory...")
        os.makedirs("test_data")
        print("Please add sample images to test_data/ directory:")
        print("- sample_aadhaar.jpg")
        print("- sample_passport.jpg")
        print("- sample_warranty.jpg")
        return
    
    # Ensure Phase 2 is enabled
    if not config.is_phase_enabled(2):
        print("\nEnabling Phase 2...")
        config.enabled_phases = [0, 1, 2]
    
    # Run tests
    test_document_ocr()
    test_roi_visualization()
    test_document_type_detection()
    test_full_pipeline_phase2()
    test_phase_comparison()
    
    print("\n" + "=" * 50)
    print("Phase 2 test suite completed!")
    print("\nKey improvements in Phase 2:")
    print("- Document-specific OCR configurations")
    print("- ROI-based field extraction")
    print("- Higher accuracy for known document types")
    print("- Field-level confidence scoring")


if __name__ == "__main__":
    main()
