"""
OCR Pipeline - Confidence and Validation Framework

Handles field-level confidence scoring and validation of extracted data.
Provides pattern matching, semantic validation, and confidence calculation.
"""

import re
import logging
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
import hashlib

logger = logging.getLogger(__name__)


class ValidationRule:
    """Defines validation rules for a specific field type"""
    
    def __init__(self, 
                 pattern: Optional[str] = None,
                 length: Optional[int] = None,
                 min_length: Optional[int] = None,
                 max_length: Optional[int] = None,
                 required: bool = False,
                 checksum: bool = False,
                 date_formats: Optional[List[str]] = None,
                 value_range: Optional[Tuple[Any, Any]] = None):
        self.pattern = re.compile(pattern) if pattern else None
        self.length = length
        self.min_length = min_length
        self.max_length = max_length
        self.required = required
        self.checksum = checksum
        self.date_formats = date_formats or []
        self.value_range = value_range


class FieldValidator:
    """Validates and calculates confidence for extracted fields"""
    
    # Validation rules for common field types
    VALIDATION_RULES = {
        "aadhaar_number": ValidationRule(
            pattern=r"\b\d{4}\s\d{4}\s\d{4}\b",
            length=12,
            checksum=True
        ),
        "passport_number": ValidationRule(
            pattern=r"[A-Z][0-9]{7}",
            length=8
        ),
        "pan_number": ValidationRule(
            pattern=r"[A-Z]{5}[0-9]{4}[A-Z]",
            length=10
        ),
        "voter_id": ValidationRule(
            pattern=r"[A-Z]{3}[0-9]{7}",
            length=10
        ),
        "driving_license": ValidationRule(
            pattern=r"[A-Z]{2}[0-9]{13}",
            length=15
        ),
        "date_of_birth": ValidationRule(
            date_formats=["DD/MM/YYYY", "YYYY-MM-DD", "DD-MM-YYYY"],
            value_range=(1900, 2030)
        ),
        "date_of_issue": ValidationRule(
            date_formats=["DD/MM/YYYY", "YYYY-MM-DD", "DD-MM-YYYY"],
            value_range=(1900, 2030)
        ),
        "date_of_expiry": ValidationRule(
            date_formats=["DD/MM/YYYY", "YYYY-MM-DD", "DD-MM-YYYY"],
            value_range=(2025, 2050)
        ),
        "full_name": ValidationRule(
            min_length=2,
            max_length=100,
            pattern=r"[A-Za-z\s\.]+"
        ),
        "holders_full_name": ValidationRule(
            min_length=2,
            max_length=100,
            pattern=r"[A-Za-z\s\.]+"
        ),
        "gender": ValidationRule(
            pattern=r"(Male|Female|Other|M|F)",
            length=1
        ),
        "pincode": ValidationRule(
            pattern=r"\b\d{6}\b",
            length=6
        ),
        "mobile_number": ValidationRule(
            pattern=r"[6-9]\d{9}",
            length=10
        ),
        "policy_number": ValidationRule(
            min_length=5,
            max_length=30
        ),
        "vehicle_number": ValidationRule(
            pattern=r"[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}",
            length=10
        ),
        "serial_number": ValidationRule(
            min_length=5,
            max_length=50
        ),
        "purchase_date": ValidationRule(
            date_formats=["DD/MM/YYYY", "YYYY-MM-DD", "DD-MM-YYYY"]
        ),
        "warranty_period": ValidationRule(
            pattern=r"\d+\s*(years?|months?|days?)",
            min_length=3
        ),
        "product_name": ValidationRule(
            min_length=3,
            max_length=100
        ),
        "item_number": ValidationRule(
            min_length=5,
            max_length=30
        )
    }
    
    def __init__(self):
        self.confidence_weights = {
            "ocr_confidence": 0.4,
            "pattern_match": 0.3,
            "semantic_valid": 0.2,
            "context_consistency": 0.1
        }
    
    def extract_fields(self, 
                      text: str, 
                      document_type: str, 
                      ocr_words: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """
        Extract and validate fields from text
        
        Args:
            text: Extracted text from OCR
            document_type: Type of document
            ocr_words: List of OCR words with confidence scores
            
        Returns:
            Dictionary with extracted fields and their confidence scores
        """
        # Define which fields to extract for each document type
        field_mappings = {
            "id_card": ["full_name", "date_of_birth", "gender", "aadhaar_number"],
            "passport": ["passport_number", "holders_full_name", "date_of_birth", 
                        "date_of_issue", "date_of_expiry", "place_of_issue"],
            "tax_document": ["pan_number", "full_name", "date_of_birth"],
            "warranty_document": ["product_name", "serial_number", "purchase_date", 
                                "warranty_period"],
            "insurance_document": ["policy_number", "insured_name", "vehicle_number", 
                                 "expiry_date"]
        }
        
        fields_to_extract = field_mappings.get(document_type, [])
        extracted_fields = {}
        
        for field_name in fields_to_extract:
            result = self.extract_field(text, field_name, ocr_words)
            if result:
                extracted_fields[field_name] = result
        
        return extracted_fields
    
    def extract_field(self, 
                     text: str, 
                     field_name: str, 
                     ocr_words: Optional[List[Dict]] = None) -> Optional[Dict[str, Any]]:
        """
        Extract a specific field from text
        
        Returns:
            Dict with 'value', 'confidence', and 'validation_details'
        """
        rule = self.VALIDATION_RULES.get(field_name)
        if not rule:
            # Simple extraction for unknown field types
            return {
                "value": text.strip(),
                "confidence": 50,
                "validation_details": {"status": "unknown_field"}
            }
        
        # Try different extraction strategies based on field type
        extracted_value = None
        
        # Strategy 1: Pattern matching
        if rule.pattern:
            matches = rule.pattern.findall(text)
            if matches:
                extracted_value = matches[0]
        
        # Strategy 2: Keyword-based extraction for common patterns
        if not extracted_value:
            extracted_value = self._extract_by_keywords(text, field_name)
        
        # Strategy 3: Fallback extraction
        if not extracted_value:
            extracted_value = self._extract_fallback(text, field_name)
        
        if not extracted_value:
            return None
        
        # Clean and validate the extracted value
        cleaned_value = self._clean_value(extracted_value, field_name)
        validation_result = self.validate_field(cleaned_value, field_name)
        
        # Calculate confidence
        confidence = self._calculate_confidence(
            cleaned_value, 
            field_name, 
            validation_result, 
            ocr_words
        )
        
        return {
            "value": cleaned_value,
            "confidence": confidence,
            "validation_details": validation_result
        }
    
    def _extract_by_keywords(self, text: str, field_name: str) -> Optional[str]:
        """Extract field value using keyword patterns"""
        text_lower = text.lower()
        
        # Define keyword patterns for each field type
        keyword_patterns = {
            "aadhaar_number": [
                r"aadhaar[:\s]+(\d{4}\s\d{4}\s\d{4})",
                r"uid[:\s]+(\d{4}\s\d{4}\s\d{4})",
                r"(\d{4}\s\d{4}\s\d{4})"
            ],
            "passport_number": [
                r"passport no[:\s]+([A-Z][0-9]{7})",
                r"passport number[:\s]+([A-Z][0-9]{7})",
                r"no[:\s]+([A-Z][0-9]{7})"
            ],
            "date_of_birth": [
                r"d\.?o\.?b\.?[:\s]+(\d{2}[/\-]\d{2}[/\-]\d{4})",
                r"date of birth[:\s]+(\d{2}[/\-]\d{2}[/\-]\d{4})",
                r"born[:\s]+(\d{2}[/\-]\d{2}[/\-]\d{4})"
            ],
            "full_name": [
                r"name[:\s]+([A-Za-z\s]+)",
                r"customer name[:\s]+([A-Za-z\s]+)"
            ]
        }
        
        patterns = keyword_patterns.get(field_name, [])
        
        for pattern in patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_fallback(self, text: str, field_name: str) -> Optional[str]:
        """Fallback extraction method"""
        # For now, return None - can be enhanced with ML-based extraction
        return None
    
    def _clean_value(self, value: str, field_name: str) -> str:
        """Clean extracted value"""
        # Remove extra whitespace
        value = re.sub(r'\s+', ' ', value.strip())
        
        # Field-specific cleaning
        if field_name in ["aadhaar_number", "mobile_number"]:
            # Remove spaces
            value = re.sub(r'\s', '', value)
        elif field_name.endswith("date"):
            # Standardize date format
            value = re.sub(r'[.\-]', '/', value)
        
        return value
    
    def validate_field(self, value: str, field_name: str) -> Dict[str, Any]:
        """Validate a field value against its rules"""
        rule = self.VALIDATION_RULES.get(field_name)
        if not rule:
            return {"status": "no_rule"}
        
        validation_result = {
            "status": "valid",
            "errors": [],
            "warnings": []
        }
        
        # Length validation
        if rule.length and len(value) != rule.length:
            validation_result["status"] = "invalid"
            validation_result["errors"].append(f"Length must be {rule.length}")
        elif rule.min_length and len(value) < rule.min_length:
            validation_result["status"] = "invalid"
            validation_result["errors"].append(f"Minimum length is {rule.min_length}")
        elif rule.max_length and len(value) > rule.max_length:
            validation_result["status"] = "invalid"
            validation_result["errors"].append(f"Maximum length is {rule.max_length}")
        
        # Pattern validation
        if rule.pattern and not rule.pattern.fullmatch(value):
            validation_result["status"] = "invalid"
            validation_result["errors"].append("Pattern mismatch")
        
        # Date validation
        if rule.date_formats:
            if not self._validate_date(value, rule.date_formats, rule.value_range):
                validation_result["status"] = "invalid"
                validation_result["errors"].append("Invalid date")
        
        # Checksum validation
        if rule.checksum and field_name == "aadhaar_number":
            if not self._validate_aadhaar_checksum(value):
                validation_result["status"] = "warning"
                validation_result["warnings"].append("Checksum validation failed")
        
        # Value range validation
        if rule.value_range and value.isdigit():
            num_value = int(value)
            if not (rule.value_range[0] <= num_value <= rule.value_range[1]):
                validation_result["status"] = "invalid"
                validation_result["errors"].append(
                    f"Value must be between {rule.value_range[0]} and {rule.value_range[1]}"
                )
        
        return validation_result
    
    def _validate_date(self, date_str: str, formats: List[str], 
                      value_range: Optional[Tuple[int, int]] = None) -> bool:
        """Validate date string against multiple formats"""
        for fmt in formats:
            try:
                if fmt == "DD/MM/YYYY":
                    day, month, year = map(int, date_str.split('/'))
                elif fmt == "YYYY-MM-DD":
                    year, month, day = map(int, date_str.split('-'))
                elif fmt == "DD-MM-YYYY":
                    day, month, year = map(int, date_str.split('-'))
                else:
                    continue
                
                # Basic date validation
                if not (1 <= month <= 12 and 1 <= day <= 31):
                    continue
                
                if value_range and not (value_range[0] <= year <= value_range[1]):
                    continue
                
                return True
            except:
                continue
        
        return False
    
    def _validate_aadhaar_checksum(self, aadhaar: str) -> bool:
        """Validate Aadhaar number using Verhoeff algorithm"""
        # Simplified checksum validation
        # In production, implement actual Verhoeff algorithm
        if len(aadhaar) != 12 or not aadhaar.isdigit():
            return False
        
        # For now, just check if it's all digits
        return True
    
    def _calculate_confidence(self, 
                            value: str, 
                            field_name: str, 
                            validation_result: Dict, 
                            ocr_words: Optional[List[Dict]] = None) -> float:
        """Calculate confidence score for extracted field"""
        scores = {}
        
        # OCR confidence (if available)
        if ocr_words:
            # Find matching words and get their confidence
            word_confidences = []
            for word_info in ocr_words:
                if value.lower() in word_info.get("text", "").lower():
                    word_confidences.append(word_info.get("confidence", 0))
            
            if word_confidences:
                scores["ocr_confidence"] = sum(word_confidences) / len(word_confidences)
            else:
                scores["ocr_confidence"] = 70  # Default if no direct match
        else:
            scores["ocr_confidence"] = 70
        
        # Pattern match confidence
        if validation_result["status"] == "valid":
            scores["pattern_match"] = 100
        elif validation_result["status"] == "warning":
            scores["pattern_match"] = 70
        else:
            scores["pattern_match"] = 30
        
        # Semantic validation
        rule = self.VALIDATION_RULES.get(field_name)
        if rule:
            if rule.pattern and rule.pattern.fullmatch(value):
                scores["semantic_valid"] = 100
            elif validation_result["status"] != "invalid":
                scores["semantic_valid"] = 80
            else:
                scores["semantic_valid"] = 20
        else:
            scores["semantic_valid"] = 50
        
        # Context consistency (placeholder for future enhancement)
        scores["context_consistency"] = 80
        
        # Calculate weighted average
        total_confidence = sum(
            scores[key] * self.confidence_weights[key] 
            for key in scores
        )
        
        return round(total_confidence, 2)
    
    def validate_extraction(self, 
                          extracted_fields: Dict[str, Any], 
                          document_type: str) -> Dict[str, Any]:
        """
        Validate overall extraction results
        
        Returns:
            Dict with overall validation status and metrics
        """
        if not extracted_fields:
            return {
                "status": "no_fields",
                "message": "No fields extracted",
                "overall_confidence": 0
            }
        
        # Calculate field-level metrics
        total_fields = len(extracted_fields)
        valid_fields = sum(
            1 for field in extracted_fields.values() 
            if field.get("validation_details", {}).get("status") == "valid"
        )
        
        # Calculate overall confidence
        confidences = [
            field.get("confidence", 0) 
            for field in extracted_fields.values()
        ]
        overall_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        # Determine validation status
        if valid_fields == total_fields:
            status = "valid"
        elif valid_fields > 0:
            status = "partial"
        else:
            status = "invalid"
        
        return {
            "status": status,
            "total_fields": total_fields,
            "valid_fields": valid_fields,
            "invalid_fields": total_fields - valid_fields,
            "overall_confidence": overall_confidence,
            "field_details": {
                name: field.get("validation_details", {})
                for name, field in extracted_fields.items()
            }
        }
