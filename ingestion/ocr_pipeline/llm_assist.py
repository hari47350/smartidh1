"""
OCR Pipeline - Phase 5: LLM Assist

Uses Groq LLM to assist with OCR when traditional methods fail:
- Text correction and enhancement
- Contextual field extraction
- Document classification
- Data validation and correction
- Confidence boosting with reasoning
"""

import json
import logging
import time
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from .config import OCRConfig

logger = logging.getLogger(__name__)


@dataclass
class LLMResult:
    """Result from LLM processing"""
    success: bool
    corrected_text: str
    extracted_fields: Dict[str, Any]
    confidence: float
    reasoning: str
    processing_time: float
    error: Optional[str] = None


class LLMAssist:
    """LLM-powered OCR assistance using Groq"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        self.client = None
        self.model = config.phase_5_model
        self.temperature = config.phase_5_temperature
        self.max_tokens = config.phase_5_max_tokens
        self.timeout = config.phase_5_timeout
        self._initialize_client()
        
        logger.info(f"LLMAssist initialized with model: {self.model}")
    
    def _initialize_client(self):
        """Initialize Groq client"""
        try:
            from classification.engine import get_groq_client
            self.client = get_groq_client()
            logger.info("Groq client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Groq client: {str(e)}")
            self.client = None
    
    def is_available(self) -> bool:
        """Check if LLM assist is available"""
        return self.client is not None
    
    def process_document(self, 
                        text: str, 
                        document_type: Optional[str] = None,
                        previous_results: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Process document with LLM assistance
        
        Args:
            text: OCR text from previous phases
            document_type: Known document type (if any)
            previous_results: Results from previous phases
        """
        start_time = time.time()
        
        if not self.is_available():
            return {
                "success": False,
                "error": "LLM not available",
                "processing_time": time.time() - start_time
            }
        
        try:
            # Step 1: Correct OCR text
            corrected_result = self._correct_text(text, document_type)
            
            # Step 2: Extract fields with context
            fields_result = self._extract_fields_llm(
                corrected_result["corrected_text"], 
                document_type
            )
            
            # Step 3: Validate and correct fields
            validated_result = self._validate_and_correct_fields(
                fields_result["fields"],
                document_type
            )
            
            # Step 4: Classify if needed
            if not document_type:
                classification_result = self._classify_document(
                    corrected_result["corrected_text"]
                )
                document_type = classification_result.get("document_type")
            
            # Calculate overall confidence
            confidences = [
                corrected_result.get("confidence", 0),
                fields_result.get("confidence", 0),
                validated_result.get("confidence", 0)
            ]
            overall_confidence = sum(c for c in confidences if c > 0) / len(confidences)
            
            result = {
                "success": True,
                "original_text": text,
                "corrected_text": corrected_result["corrected_text"],
                "document_type": document_type,
                "extracted_fields": validated_result["fields"],
                "confidence": overall_confidence,
                "corrections": corrected_result.get("corrections", []),
                "reasoning": validated_result.get("reasoning", ""),
                "processing_time": time.time() - start_time,
                "llm_calls": 3 if document_type else 4
            }
            
            logger.info(f"LLM Assist completed in {result['processing_time']:.2f}s")
            return result
            
        except Exception as e:
            logger.error(f"LLM Assist failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "processing_time": time.time() - start_time
            }
    
    def _correct_text(self, text: str, document_type: Optional[str]) -> Dict[str, Any]:
        """Correct OCR errors using LLM"""
        prompt = f"""
You are an OCR text correction expert. Correct the following text while preserving the original meaning and structure.

Document type: {document_type or 'Unknown'}

Rules for correction:
1. Fix common OCR errors (0/O, 1/I/l, 5/S, etc.)
2. Preserve numbers, dates, and special characters
3. Maintain original line breaks and spacing
4. Do not add information not present in original
5. Focus on making text readable and accurate

Original text:
\"\"\"
{text}
\"\"\"

Provide corrected text and list of corrections made. Respond in JSON format:
{{
    "corrected_text": "...",
    "corrections": [
        {{
            "original": "...",
            "corrected": "...",
            "reason": "..."
        }}
    ],
    "confidence": 85.0
}}
"""
        
        try:
            response = self._call_llm(prompt)
            return self._parse_llm_response(response)
        except Exception as e:
            logger.error(f"Text correction failed: {str(e)}")
            return {
                "corrected_text": text,
                "corrections": [],
                "confidence": 0
            }
    
    def _extract_fields_llm(self, text: str, document_type: Optional[str]) -> Dict[str, Any]:
        """Extract fields using LLM understanding"""
        # Import field schemas
        try:
            from classification.field_schemas import FIELD_SCHEMAS
            schemas = FIELD_SCHEMAS.get(document_type, [])
        except ImportError:
            schemas = []
        
        fields_list = ", ".join(schemas) if schemas else "all relevant fields"
        
        prompt = f"""
You are a document field extraction expert. Extract specific fields from the following text.

Document type: {document_type or 'Unknown'}
Fields to extract: {fields_list}

Rules:
1. Extract only the requested fields
2. Provide confidence scores (0-100)
3. Include reasoning for each extraction
4. Handle variations and formats
5. Return "null" if field not found

Text:
\"\"\"
{text}
\"\"\"

Respond in JSON format:
{{
    "fields": {{
        "field_name": {{
            "value": "...",
            "confidence": 95.0,
            "reasoning": "Found at line X as...",
            "position": "line X"
        }}
    }},
    "overall_confidence": 90.0
}}
"""
        
        try:
            response = self._call_llm(prompt)
            return self._parse_llm_response(response)
        except Exception as e:
            logger.error(f"Field extraction failed: {str(e)}")
            return {
                "fields": {},
                "overall_confidence": 0
            }
    
    def _validate_and_correct_fields(self, fields: Dict, document_type: Optional[str]) -> Dict[str, Any]:
        """Validate and correct extracted fields"""
        prompt = f"""
You are a data validation expert. Validate and correct the following extracted fields.

Document type: {document_type or 'Unknown'}

Validation rules:
1. Check format consistency (dates, numbers, IDs)
2. Validate against known patterns
3. Correct obvious errors
4. Flag suspicious data
5. Provide reasoning for corrections

Fields to validate:
{json.dumps(fields, indent=2)}

Respond in JSON format:
{{
    "validated_fields": {{
        "field_name": {{
            "value": "...",
            "confidence": 95.0,
            "status": "valid/corrected/suspicious",
            "corrections": "...",
            "reasoning": "..."
        }}
    }},
    "overall_confidence": 90.0,
    "reasoning": "Overall validation summary..."
}}
"""
        
        try:
            response = self._call_llm(prompt)
            return self._parse_llm_response(response)
        except Exception as e:
            logger.error(f"Field validation failed: {str(e)}")
            return {
                "fields": fields,
                "confidence": 0,
                "reasoning": "Validation failed"
            }
    
    def _classify_document(self, text: str) -> Dict[str, Any]:
        """Classify document when traditional methods fail"""
        prompt = f"""
You are a document classification expert. Classify the following document text.

Supported document types:
- id_card: ID cards, Aadhaar, voter ID
- passport: Passport documents
- warranty_document: Warranty cards, certificates
- tax_document: PAN card, tax forms
- receipt: Purchase receipts, bills
- general: General documents

Text:
\"\"\"
{text}
\"\"\"

Respond in JSON format:
{{
    "document_type": "type",
    "confidence": 95.0,
    "reasoning": "Classified as... because..."
}}
"""
        
        try:
            response = self._call_llm(prompt)
            return self._parse_llm_response(response)
        except Exception as e:
            logger.error(f"Document classification failed: {str(e)}")
            return {
                "document_type": "general",
                "confidence": 0,
                "reasoning": "Classification failed"
            }
    
    def _call_llm(self, prompt: str) -> str:
        """Make LLM API call"""
        if not self.client:
            raise ValueError("LLM client not initialized")
        
        messages = [
            {"role": "system", "content": "You are an expert OCR assistant. Always respond in valid JSON format."},
            {"role": "user", "content": prompt}
        ]
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            response_format={"type": "json_object"}
        )
        
        return response.choices[0].message.content
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM JSON response"""
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response: {response}")
            # Try to extract JSON from response
            match = re.search(r'\{.*\}', response, re.DOTALL)
            if match:
                return json.loads(match.group())
            raise ValueError("Invalid JSON response from LLM")
    
    def enhance_confidence(self, 
                          text: str, 
                          fields: Dict, 
                          document_type: str) -> Dict[str, Any]:
        """Enhance confidence scores with LLM validation"""
        prompt = f"""
You are a confidence assessment expert. Evaluate the quality of OCR extraction.

Document type: {document_type}

Text:
\"\"\"
{text}
\"\"\"

Extracted fields:
{json.dumps(fields, indent=2)}

Evaluate and provide:
1. Overall text quality (0-100)
2. Field extraction confidence (0-100)
3. Identify any suspicious or incorrect extractions
4. Provide reasoning for scores

Respond in JSON format:
{{
    "text_quality": 90.0,
    "field_confidence": 85.0,
    "suspicious_fields": ["field1", "field2"],
    "reasoning": "Overall assessment..."
}}
"""
        
        try:
            response = self._call_llm(prompt)
            return self._parse_llm_response(response)
        except Exception as e:
            logger.error(f"Confidence enhancement failed: {str(e)}")
            return {
                "text_quality": 0,
                "field_confidence": 0,
                "suspicious_fields": [],
                "reasoning": "Assessment failed"
            }
    
    def extract_with_context(self, 
                           text: str, 
                           context: Dict[str, Any]) -> Dict[str, Any]:
        """Extract fields with additional context"""
        prompt = f"""
You are an advanced field extraction expert. Extract fields using additional context.

Context:
{json.dumps(context, indent=2)}

Text:
\"\"\"
{text}
\"\"\"

Extract all relevant fields based on the context. Be thorough and accurate.

Respond in JSON format:
{{
    "fields": {{
        "field_name": {{
            "value": "...",
            "confidence": 95.0,
            "source": "direct/inferred/calculated",
            "reasoning": "..."
        }}
    }},
    "missing_fields": ["field1", "field2"],
    "overall_confidence": 90.0
}}
"""
        
        try:
            response = self._call_llm(prompt)
            return self._parse_llm_response(response)
        except Exception as e:
            logger.error(f"Contextual extraction failed: {str(e)}")
            return {
                "fields": {},
                "missing_fields": [],
                "overall_confidence": 0
            }
