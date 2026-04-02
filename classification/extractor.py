"""
Field extraction using LLM
Follows Francis's instructions for field extraction
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from groq import Groq
from classification.document_definitions import DOCUMENT_DEFINITIONS

logger = logging.getLogger(__name__)
LLM_MODEL = "llama-3.1-8b-instant"

def get_groq_client() -> Optional[Groq]:
    """Get Groq client with API key"""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        logger.warning("GROQ_API_KEY not found in environment")
        return None
    return Groq(api_key=api_key)

def _build_extraction_prompt(document_type: str, document_text: str) -> str:
    """Build extraction prompt using DOCUMENT_DEFINITIONS"""
    
    if document_type not in DOCUMENT_DEFINITIONS:
        logger.error(f"Unknown document type: {document_type}")
        return ""
    
    doc_info = DOCUMENT_DEFINITIONS[document_type]
    description = doc_info.get("description", "")
    examples = doc_info.get("examples", [])
    fields = doc_info.get("fields", [])
    
    # Build fields section
    fields_section = "## **Fields to Extract:**\n"
    for field in fields:
        fields_section += f"- {field}\n"
    
    # Build examples section (limit to 1 example)
    examples_section = ""
    if examples:
        examples_section = "## **Example Document:**\n"
        examples_section += f'"{examples[0]}"\n\n'
    
    prompt = f"""You are an expert document field extraction system for Indian documents.

**Document Type:** {document_type}
**Description:** {description}

{fields_section}

{examples_section}
**Document Text to Extract From:**
{document_text[:4000]}

**Instructions:**
1. Extract ONLY the fields listed above
2. If a field is not present, return an empty string ""
3. Format dates as DD-MM-YYYY
4. Clean and normalize text values
5. Return ONLY valid JSON with the exact field names above
6. Do not include any additional text or explanations

**Expected JSON Response Format:**
{{
  "{fields[0] if fields else "field1"}": "value1",
  "{fields[1] if len(fields) > 1 else "field2"}": "value2",
  ...
}}

**Important Rules:**
- Return ONLY the JSON object
- No markdown, no code blocks
- No additional explanations
- Use empty string "" for missing fields
"""
    
    return prompt

def extract_fields(extracted_text: str, document_type: str) -> Dict[str, Any]:
    """
    Extract fields from document text
    
    Args:
        extracted_text: OCR extracted text
        document_type: Document type from classification step
        
    Returns:
        Dictionary of extracted fields
    """
    try:
        # Validate document type
        if document_type not in DOCUMENT_DEFINITIONS:
            logger.error(f"Invalid document type for extraction: {document_type}")
            return {}
        
        # Get fields for this document type
        fields = DOCUMENT_DEFINITIONS[document_type].get("fields", [])
        if not fields:
            logger.warning(f"No fields defined for document type: {document_type}")
            return {}
        
        # Build prompt
        prompt = _build_extraction_prompt(document_type, extracted_text)
        if not prompt:
            return {}
        
        # Get Groq client
        client = get_groq_client()
        if not client:
            logger.error("Groq client not available for extraction")
            return {}
        
        # Call LLM for extraction
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {
                    "role": "system", 
                    "content": "You are a precise document field extraction system. Always return valid JSON."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=1000,
            response_format={"type": "json_object"}  # Critical for Groq
        )
        
        # Parse response
        extracted_data = json.loads(response.choices[0].message.content)
        
        # Validate all required fields are present
        validated_data = {}
        for field in fields:
            if field in extracted_data:
                validated_data[field] = extracted_data[field]
            else:
                validated_data[field] = ""
        
        logger.info(f"Successfully extracted {len(validated_data)} fields for {document_type}")
        return validated_data
        
    except Exception as e:
        logger.error(f"Field extraction failed for {document_type}: {e}", exc_info=True)
        return {}