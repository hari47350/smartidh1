# classifier.py

import json
import logging
import re
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum

import httpx
from groq import Groq
from pydantic import BaseModel, Field, validator
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from document_definitions import DOCUMENT_DEFINITIONS

logger = logging.getLogger(__name__)

# Create an Enum for document types from the keys of DOCUMENT_DEFINITIONS
class DocumentType(str, Enum):
    UNKNOWN = "unknown"
    # Dynamically create the other types
    for doc_type in DOCUMENT_DEFINITIONS.keys():
        locals()[doc_type.upper()] = doc_type

    # Now, remove the temporary variable
    del doc_type

    @classmethod
    def _missing_(cls, value):
        return cls.UNKNOWN


class ClassificationResult(BaseModel):
    document_type: DocumentType = Field(..., description="Classified document type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence score")
    reasoning: str = Field(..., description="Brief explanation for classification")
    matched_fields: List[str] = Field(default=[], description="Fields that matched this document type")
    processing_time_ms: Optional[int] = Field(None, description="Time taken for classification")

    @validator('confidence')
    def validate_confidence(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"Confidence must be between 0 and 1, got {v}")
        return round(v, 3)

    @validator('document_type')
    def handle_low_confidence(cls, v, values):
        if 'confidence' in values and values['confidence'] < 0.5:
            return DocumentType.UNKNOWN
        return v


class DocumentClassifier:
    def __init__(
        self,
        groq_api_key: str,
        model: str = "llama3-70b-8192",
        temperature: float = 0.1,
        max_tokens: int = 500
    ):
        self.client = Groq(api_key=groq_api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.prompt_template = self._build_prompt_template()
        
        self.total_classifications = 0
        self.successful_classifications = 0
        self.failed_classifications = 0
        
        logger.info(f"DocumentClassifier initialized with model: {model}")

    def _build_prompt_template(self) -> str:
        # Build the prompt from DOCUMENT_DEFINITIONS
        supported_types_section = "## **Supported Document Types with One-Line Descriptions:**\n\n"
        examples_section = "## **Examples for Each Document Type (2 examples per type):**\n\n"
        
        for i, (doc_type, definition) in enumerate(DOCUMENT_DEFINITIONS.items(), 1):
            supported_types_section += f"{i}. **{doc_type}** - {definition['description']}\n"
            
            examples_section += f"### **{doc_type} examples:**\n"
            for j, example in enumerate(definition['examples'], 1):
                examples_section += f"{j}. \"{example}\"\n"
            examples_section += "\n"
        
        prompt = f"""You are an expert document classification system for Indian documents. 
Classify the given document text into one of the following document types:

{supported_types_section.strip()}

{examples_section.strip()}

## **Document to Classify:**
{{document_text}}

## **Important Instructions:**
1. Analyze the document text carefully
2. Compare with all {len(DOCUMENT_DEFINITIONS)} document types and their examples
3. Identify the best matching document type
4. Consider Indian document formats, date patterns (DD-MM-YYYY), and typical fields
5. Return ONLY valid JSON, no additional text

## **Expected JSON Response Format:**
{{
    "document_type": "identified_type",  // Must be one of: {', '.join(DOCUMENT_DEFINITIONS.keys())}
    "confidence": 0.95,  // Between 0.0 and 1.0
    "reasoning": "Brief explanation of classification decision",
    "matched_fields": ["list", "of", "matching", "characteristics"]
}}

## **Rules:**
- If confidence is below 0.5, set document_type to "unknown"
- Dates are typically in DD-MM-YYYY format in Indian documents
- Return ONLY the JSON object, no markdown, no code blocks
"""
        return prompt

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, json.JSONDecodeError)),
        reraise=True
    )
    async def classify(self, document_text: str) -> ClassificationResult:
        start_time = datetime.now()
        self.total_classifications += 1
        
        try:
            prompt = self.prompt_template.format(
                document_text=document_text[:5000]
            )
            
            logger.debug(f"Classifying document with {len(document_text)} characters")
            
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
                response_format={"type": "json_object"},
                timeout=30.0
            )
            
            response_content = response.choices[0].message.content
            
            try:
                result_dict = json.loads(response_content)
            except json.JSONDecodeError:
                json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
                if json_match:
                    result_dict = json.loads(json_match.group())
                else:
                    raise ValueError(f"Invalid JSON response: {response_content[:100]}")
            
            required_fields = ["document_type", "confidence", "reasoning"]
            for field in required_fields:
                if field not in result_dict:
                    raise ValueError(f"Missing required field in response: {field}")
            
            processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
            result_dict["processing_time_ms"] = processing_time
            
            # Convert the string document_type to the Enum
            try:
                result_dict["document_type"] = DocumentType(result_dict["document_type"])
            except ValueError:
                result_dict["document_type"] = DocumentType.UNKNOWN
            
            classification_result = ClassificationResult(**result_dict)
            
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
            
            processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
            return ClassificationResult(
                document_type=DocumentType.UNKNOWN,
                confidence=0.0,
                reasoning=f"Classification failed: {str(e)}",
                matched_fields=[],
                processing_time_ms=processing_time
            )

    # ... (other methods remain the same, but adjust for the new Enum)