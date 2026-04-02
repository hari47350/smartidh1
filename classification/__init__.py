"""
Document classification module for Smart IDH
"""

from .engine import (
    DocumentClassifier,
    DocumentType,
    ClassificationResult,
    classify_document,
    get_classifier,
    get_groq_client
)

from .document_definitions import DOCUMENT_DEFINITIONS
from .field_schemas import FIELD_SCHEMAS
from .extractor import extract_fields

__all__ = [
    'DocumentClassifier',
    'DocumentType',
    'ClassificationResult',
    'classify_document',
    'get_classifier',
    'get_groq_client',
    'DOCUMENT_DEFINITIONS',
    'FIELD_SCHEMAS',
    'extract_fields'
]

__version__ = '1.0.0'