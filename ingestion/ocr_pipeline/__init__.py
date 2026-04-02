"""
OCR Pipeline - Phased Document Processing System

This module implements a production-grade, phased OCR pipeline that:
1. Assesses input quality
2. Applies appropriate OCR techniques based on document type and quality
3. Provides confidence scoring and validation
4. Supports graceful degradation and escalation

Phases:
- Phase 0: Input Quality Gate
- Phase 1: Universal OCR (Fast Path)
- Phase 2: Document-Aware OCR
- Phase 3: Aggressive Preprocessing
- Phase 4: Multi-OCR Ensemble (Optional)
- Phase 5: LLM Assist (Optional)
"""

from .config import OCRConfig, config
from .pipeline import OCRPipeline

# Create global pipeline instance
pipeline = OCRPipeline()

def process_image(image_path: str, document_type: str = None, context: dict = None):
    """Process image through the OCR pipeline"""
    return pipeline.process(image_path, document_type, context)

__version__ = "1.0.0"
__all__ = ["OCRConfig", "config", "OCRPipeline", "process_image", "pipeline"]
