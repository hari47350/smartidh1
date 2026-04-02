#!/usr/bin/env python3
"""
Test script for the new OCR Pipeline

This script tests the phased OCR pipeline with sample images
to validate functionality and measure performance.
"""

import os
import sys
import time
import json
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ingestion.ocr_pipeline import process_image, config
from ingestion.ocr_pipeline.quality_gate import QualityGate
from ingestion.ocr_pipeline.universal_ocr import UniversalOCR


def test_quality_gate():
    """Test Phase 0: Quality Gate"""
    print("\n=== Testing Quality Gate ===")
    
    # Create a dummy test image path
    test_image = "test_data/sample_aadhaar.jpg"
    
    if not os.path.exists(test_image):
        print(f"Test image not found: {test_image}")
        print("Creating test directory and placeholder...")
        os.makedirs("test_data", exist_ok=True)
        print("Please add sample images to test_data/ directory")
        return
    
    quality_gate = QualityGate(config)
    result = quality_gate.assess(test_image)
    
    print(f"Quality Score: {result['quality_score']:.1f}")
    print(f"Passed: {result['passed']}")
    print(f"Checks: {list(result['checks'].keys())}")
    
    if result['recommendations']:
        print(f"Recommendations: {result['recommendations']}")


def test_universal_ocr():
    """Test Phase 1: Universal OCR"""
    print("\n=== Testing Universal OCR ===")
    
    test_image = "test_data/sample_aadhaar.jpg"
    
    if not os.path.exists(test_image):
        print(f"Test image not found: {test_image}")
        return
    
    ocr = UniversalOCR(config)
    
    # Validate Tesseract
    if not ocr.validate_tesseract():
        print("ERROR: Tesseract not properly installed")
        return
    
    print("Tesseract validation passed")
    
    # Perform OCR
    start_time = time.time()
    result = ocr.extract(test_image)
    elapsed = time.time() - start_time
    
    print(f"Processing time: {elapsed:.2f}s")
    print(f"Text extracted: {len(result['text'])} characters")
    print(f"Confidence: {result['confidence']:.1f}")
    print(f"Words found: {result['word_count']}")
    
    if result.get('debug'):
        print(f"Debug info: {result['debug']}")


def test_full_pipeline():
    """Test the complete OCR pipeline"""
    print("\n=== Testing Full Pipeline ===")
    
    test_image = "test_data/sample_aadhaar.jpg"
    
    if not os.path.exists(test_image):
        print(f"Test image not found: {test_image}")
        return
    
    print(f"Processing: {test_image}")
    print(f"Enabled phases: {config.enabled_phases}")
    
    # Process with pipeline
    start_time = time.time()
    result = process_image(test_image, document_type="id_card")
    elapsed = time.time() - start_time
    
    print(f"\nResults:")
    print(f"Status: {result['status']}")
    print(f"Total time: {elapsed:.2f}s")
    print(f"Phase used: {result.get('phase_used')}")
    print(f"Text length: {len(result.get('text', ''))} characters")
    print(f"Confidence: {result.get('confidence', 0):.1f}")
    
    if result.get('quality'):
        print(f"Quality score: {result['quality']['quality_score']:.1f}")
    
    if result.get('fields'):
        print(f"\nExtracted fields:")
        for field_name, field_data in result['fields'].items():
            value = field_data.get('value', '')
            confidence = field_data.get('confidence', 0)
            print(f"  {field_name}: {value} (conf: {confidence:.1f})")
    
    if result.get('warnings'):
        print(f"\nWarnings: {result['warnings']}")
    
    if result.get('errors'):
        print(f"\nErrors: {result['errors']}")
    
    # Show processing time breakdown
    if result.get('processing_time'):
        print(f"\nProcessing time breakdown:")
        for phase, time_taken in result['processing_time'].items():
            print(f"  {phase}: {time_taken:.2f}s")


def test_pipeline_metrics():
    """Test metrics collection"""
    print("\n=== Testing Metrics Collection ===")
    
    from ingestion.ocr_pipeline.metrics import metrics_collector
    
    # Get current metrics
    metrics = metrics_collector.get_aggregated_metrics()
    
    print(f"Total processed: {metrics.total_processed}")
    print(f"Success rate: {metrics.success_rate:.1f}%")
    print(f"Average confidence: {metrics.average_confidence:.1f}")
    print(f"Average processing time: {metrics.average_processing_time:.2f}s")
    
    if metrics.phase_hit_rates:
        print(f"\nPhase hit rates:")
        for phase, rate in metrics.phase_hit_rates.items():
            print(f"  Phase {phase}: {rate:.1f}%")


def enable_pipeline():
    """Enable the OCR pipeline feature flag"""
    print("\n=== Enabling OCR Pipeline ===")
    
    # Update config to enable pipeline
    config.feature_flag = True
    
    print("OCR Pipeline feature flag enabled")
    print(f"Config: feature_flag={config.feature_flag}")
    print(f"Enabled phases: {config.enabled_phases}")
    
    # Save to environment for persistence
    os.environ["OCR_ENABLE_PHASED_PIPELINE"] = "true"
    print("Set environment variable: OCR_ENABLE_PHASED_PIPELINE=true")


def main():
    """Main test function"""
    print("OCR Pipeline Test Suite")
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
    
    # Enable pipeline
    enable_pipeline()
    
    # Run tests
    test_quality_gate()
    test_universal_ocr()
    test_full_pipeline()
    test_pipeline_metrics()
    
    print("\n" + "=" * 50)
    print("Test suite completed!")
    print("\nTo use the pipeline in the frontend:")
    print("1. Set OCR_ENABLE_PHASED_PIPELINE=true in .env")
    print("2. Restart the backend server")
    print("3. Upload images through the frontend")


if __name__ == "__main__":
    main()
