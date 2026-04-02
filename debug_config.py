#!/usr/bin/env python3
"""
Debug script to check config loading
"""

import os
from dotenv import load_dotenv

# Load .env with explicit path
result = load_dotenv('.env')
print(f"Dotenv loaded: {result}")
print(f"Current directory: {os.getcwd()}")

print("Environment variables:")
print(f"OCR_ENABLE_PHASED_PIPELINE: {os.getenv('OCR_ENABLE_PHASED_PIPELINE')}")
print(f"OCR_ENABLED: {os.getenv('OCR_ENABLED')}")

# Try to load config
try:
    from ingestion.ocr_pipeline.config import OCRConfig
    
    # Create new instance
    config = OCRConfig()
    print(f"\nConfig values:")
    print(f"  - feature_flag: {config.feature_flag}")
    print(f"  - enabled: {config.enabled}")
    print(f"  - orientation_enabled: {getattr(config, 'enable_orientation_detection', 'NOT_FOUND')}")
    
    # Force clear any cached config
    OCRConfig.model_rebuild()
    config2 = OCRConfig()
    print(f"\nAfter rebuild:")
    print(f"  - feature_flag: {config2.feature_flag}")
    
    # Check env vars with prefix
    print(f"\nChecking with OCR_ prefix:")
    print(f"  - OCR_ENABLE_PHASED_PIPELINE: {os.getenv('OCR_ENABLE_PHASED_PIPELINE')}")
    print(f"  - OCR_ENABLED: {os.getenv('OCR_ENABLED')}")
    
    # Try without prefix
    print(f"\nChecking without prefix:")
    print(f"  - ENABLE_PHASED_PIPELINE: {os.getenv('ENABLE_PHASED_PIPELINE')}")
    print(f"  - ENABLED: {os.getenv('ENABLED')}")
    
    # Try with explicit env override
    config2 = OCRConfig(feature_flag=True)
    print(f"\nConfig with explicit feature_flag=True:")
    print(f"  - feature_flag: {config2.feature_flag}")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
