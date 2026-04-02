"""
Smart IDH Document Classifier - Production Implementation
Follows Francis's instructions exactly
"""

import os
import json
import re
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import asyncio
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import httpx

from groq import Groq
from pydantic import BaseModel, Field, validator
from classification.document_definitions import DOCUMENT_DEFINITIONS

# Configure logging
logger = logging.getLogger(__name__)
LLM_MODEL = "llama-3.1-8b-instant"

class DocumentType(str, Enum):
    """9 Document Types as per Francis's requirements"""
    HEALTH_REPORT = "health_report"
    PRESCRIPTION = "prescription"
    BILL_INVOICE = "bill_invoice"
    RECEIPT = "receipt"
    ID_CARD = "id_card"
    PASSPORT = "passport"
    TAX_DOCUMENT = "tax_document"
    INSURANCE_DOCUMENT = "insurance_document"
    WARRANTY = "warranty"
    UNKNOWN = "unknown"

class ClassificationResult(BaseModel):
    """Schema for classification response"""
    document_type: DocumentType = Field(..., description="Classified document type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence score")
    reasoning: str = Field(..., description="Brief explanation for classification")
    matched_fields: List[str] = Field(default=[], description="Fields that matched this document type")
    processing_time_ms: Optional[int] = Field(None, description="Time taken for classification")
    
    @validator('confidence')
    def validate_confidence(cls, v):
        """Ensure confidence is between 0 and 1"""
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"Confidence must be between 0 and 1, got {v}")
        return round(v, 3)
    
    @validator('document_type')
    def handle_low_confidence(cls, v, values):
        """Set to unknown if confidence is too low (Francis's rule)"""
        if 'confidence' in values and values['confidence'] < 0.5:
            return DocumentType.UNKNOWN
        return v

def get_groq_client():
    """Get Groq client with API key"""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        logger.warning("GROQ_API_KEY not found in environment")
        return None
    return Groq(api_key=api_key)

class DocumentClassifier:
    """
    Main document classifier following Francis's instructions:
    1. Uses LLM (Llama 4) for classification
    2. Includes one-line descriptions for all 9 document types
    3. Provides examples for each document type
    4. Returns JSON with document_type and confidence
    """
    
    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        model: str = LLM_MODEL,
        temperature: float = 0.1,
        max_tokens: int = 500
    ):
        """
        Initialize classifier with Groq client
        
        Args:
            groq_api_key: Groq API key (if None, reads from environment)
            model: LLM model to use (default: Llama 3 70B)
            temperature: Generation temperature (lower = more deterministic)
            max_tokens: Maximum tokens in response
        """
        if groq_api_key is None:
            groq_api_key = os.getenv("GROQ_API_KEY")
        
        if not groq_api_key:
            raise ValueError("Groq API key not provided and not found in environment")
        
        self.client = Groq(api_key=groq_api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        # Statistics
        self.total_classifications = 0
        self.successful_classifications = 0
        self.failed_classifications = 0
        
        logger.info(f"DocumentClassifier initialized with model: {model}")
    
    def _build_classification_prompt(self, document_text: str) -> str:
        """Build classification prompt using DOCUMENT_DEFINITIONS"""
        
        # Build document types section
        doc_types_section = "## **Supported Document Types with One-Line Descriptions:**\n\n"
        for i, (doc_type, info) in enumerate(DOCUMENT_DEFINITIONS.items(), 1):
            if doc_type != "unknown":  # Skip unknown type in list
                description = info.get("description", "")
                doc_types_section += f"{i}. **{doc_type}** - {description}\n"
        
        # Build examples section
        examples_section = "## **Examples for Each Document Type (1-2 examples per type):**\n\n"
        for doc_type, info in DOCUMENT_DEFINITIONS.items():
            if doc_type != "unknown":
                examples = info.get("examples", [])
                if examples:
                    examples_section += f"### **{doc_type} examples:**\n"
                    for j, example in enumerate(examples[:2], 1):  # Limit to 2 examples
                        examples_section += f"{j}. \"{example}\"\n"
                    examples_section += "\n"
        
        prompt = f"""You are an expert document classification system for Indian documents. 
Classify the given document text into one of the following document types:

{doc_types_section.strip()}

{examples_section.strip()}

## **Document to Classify:**
{document_text[:5000]}

## **Important Instructions:**
1. Analyze the document text carefully
2. Compare with all 9 document types and their examples
3. Identify the best matching document type
4. Consider Indian document formats, date patterns (DD-MM-YYYY), and typical fields
5. Return ONLY valid JSON, no additional text

## **Expected JSON Response Format:**
{{
    "document_type": "identified_type",  // Must be one of: {", ".join([k for k in DOCUMENT_DEFINITIONS.keys() if k != "unknown"])}
    "confidence": 0.95,  // Between 0.0 and 1.0
    "reasoning": "Brief explanation of classification decision",
    "matched_fields": ["list", "of", "matching", "characteristics"]
}}

## **Rules:**
- If confidence is below 0.5, set document_type to "unknown"
- Dates are typically in DD-MM-YYYY format in Indian documents
- Return ONLY the JSON object, no markdown, no code blocks
- Do not add any text outside the JSON object
"""
        
        return prompt
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, json.JSONDecodeError)),
        reraise=True
    )
    async def classify_async(self, document_text: str) -> ClassificationResult:
        """
        Classify a document text into one of 9 document types (Async version)
        
        Args:
            document_text: Text extracted from document via OCR
            
        Returns:
            ClassificationResult with document_type, confidence, reasoning
            
        Raises:
            ValueError: If classification fails or returns invalid response
            httpx.HTTPError: If API call fails
        """
        start_time = datetime.now()
        self.total_classifications += 1
        
        try:
            # Prepare prompt
            prompt = self._build_classification_prompt(document_text)
            
            logger.debug(f"Classifying document with {len(document_text)} characters")
            
            # Call Groq API
            response = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise document classification expert. Always return valid JSON."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                response_format={"type": "json_object"},  # Critical for Groq
                timeout=30.0
            )
            
            # Extract response
            response_content = response.choices[0].message.content
            
            # Parse JSON response
            try:
                result_dict = json.loads(response_content)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {response_content}")
                # Try to extract JSON from markdown if present
                json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
                if json_match:
                    result_dict = json.loads(json_match.group())
                else:
                    raise ValueError(f"Invalid JSON response: {response_content[:100]}")
            
            # Validate required fields
            required_fields = ["document_type", "confidence", "reasoning"]
            for field in required_fields:
                if field not in result_dict:
                    raise ValueError(f"Missing required field in response: {field}")
            
            # Ensure document_type is valid
            if result_dict["document_type"] not in [dt.value for dt in DocumentType]:
                result_dict["document_type"] = DocumentType.UNKNOWN.value
            
            # Create classification result
            processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
            result_dict["processing_time_ms"] = processing_time
            
            classification_result = ClassificationResult(**result_dict)
            
            # Update statistics
            self.successful_classifications += 1
            
            logger.info(
                f"Classification successful: {classification_result.document_type} "
                f"(confidence: {classification_result.confidence}, "
                f"time: {processing_time}ms)"
            )
            
            return classification_result
            
        except Exception as e:
            self.failed_classifications += 1
            logger.error(f"Classification failed: {str(e)}", exc_info=True)
            
            # Return unknown result with error details
            processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
            return ClassificationResult(
                document_type=DocumentType.UNKNOWN,
                confidence=0.0,
                reasoning=f"Classification failed: {str(e)}",
                matched_fields=[],
                processing_time_ms=processing_time
            )
    
    def classify_sync(self, document_text: str) -> ClassificationResult:
        """
        Synchronous wrapper for document classification
        
        Args:
            document_text: Text extracted from document via OCR
            
        Returns:
            ClassificationResult with document_type, confidence, reasoning
        """
        try:
            # Create event loop for async operation
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            result = loop.run_until_complete(self.classify_async(document_text))
            loop.close()
            
            return result
            
        except Exception as e:
            logger.error(f"Synchronous classification failed: {e}")
            return ClassificationResult(
                document_type=DocumentType.UNKNOWN,
                confidence=0.0,
                reasoning=f"Synchronous classification failed: {str(e)}",
                matched_fields=[],
                processing_time_ms=0
            )
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get classification statistics"""
        success_rate = (
            (self.successful_classifications / self.total_classifications * 100)
            if self.total_classifications > 0 else 0
        )
        
        return {
            "total_classifications": self.total_classifications,
            "successful_classifications": self.successful_classifications,
            "failed_classifications": self.failed_classifications,
            "success_rate_percent": round(success_rate, 2),
            "model": self.model,
            "temperature": self.temperature
        }

def get_classifier() -> DocumentClassifier:
    """
    Factory function to get DocumentClassifier instance
    
    Returns:
        Initialized DocumentClassifier
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY environment variable is required")
    
    return DocumentClassifier(groq_api_key=api_key)

def classify_document(text: str) -> str:
    """
    Main classification function for backward compatibility
    Used by upload.py
    
    Args:
        text: Document text to classify
        
    Returns:
        Document type as string
    """
    # For testing without API key
    if os.getenv("TEST_MODE") == "true" or not os.getenv("GROQ_API_KEY"):
        logger.warning("Using fallback keyword classification (TEST_MODE or no API key)")
        return _fallback_keyword_classification(text)
    
    try:
        classifier = get_classifier()
        result = classifier.classify_sync(text)
        
        # Apply confidence threshold (Francis's rule)
        if result.confidence < 0.5:
            return "unknown"
        
        return result.document_type.value
        
    except Exception as e:
        logger.error(f"Classification failed: {e}")
        return "unknown"

def _fallback_keyword_classification(text: str) -> str:
    """
    Fallback keyword-based classification for testing
    """
    text_lower = text.lower()
    
    # Health report - patient info + diagnosis/hospital
    if ("patient" in text_lower or "patient name" in text_lower) and \
       ("diagnosis" in text_lower or "hospital" in text_lower or "doctor" in text_lower):
        return "health_report"
    
    # Prescription - medications, dosage
    elif "prescription" in text_lower or "rx" in text_lower or "medication" in text_lower or "tablet" in text_lower:
        return "prescription"
    
    # Bill/Invoice - invoice number, GST, amount
    elif "invoice" in text_lower or "gstin" in text_lower or "bill" in text_lower or "total" in text_lower:
        return "bill_invoice"
    
    # Receipt - receipt number, payment, transaction
    elif "receipt" in text_lower or "payment" in text_lower or "transaction" in text_lower:
        return "receipt"
    
    # ID Card - Aadhaar, Voter ID, Driving License
    elif "aadhaar" in text_lower or "voter" in text_lower or "driving" in text_lower or "id card" in text_lower:
        return "id_card"
    
    # Passport - passport number, nationality
    elif "passport" in text_lower or "passport no" in text_lower or "nationality" in text_lower:
        return "passport"
    
    # Tax Document - PAN, income tax
    elif "pan" in text_lower or "tax" in text_lower or "income" in text_lower:
        return "tax_document"
    
    # Insurance Document - policy, insurance, premium
    elif "policy" in text_lower or "insurance" in text_lower or "premium" in text_lower:
        return "insurance_document"
    
    # Warranty - warranty, guarantee, serial number
    elif "warranty" in text_lower or "guarantee" in text_lower or "serial" in text_lower:
        return "warranty"
    
    else:
        return "unknown"