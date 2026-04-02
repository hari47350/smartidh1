"""
OCR Pipeline - Phase 2: Document-Aware OCR

Optimizes OCR processing based on document type with:
- Document-specific PSM configurations
- ROI (Region of Interest) detection
- Field-level confidence scoring
- Smart cropping and preprocessing
"""

import cv2
import numpy as np
import pytesseract
import logging
import time
from typing import Dict, List, Optional, Tuple, Any
from PIL import Image
import re

from .config import OCRConfig

logger = logging.getLogger(__name__)


class DocumentAwareOCR:
    """Document-aware OCR processing with ROI detection"""
    
    # Document-specific OCR configurations
    DOCUMENT_CONFIGS = {
        "id_card": {
            "psm": 7,  # Single text line
            "roi_fields": {
                "aadhaar_number": [(0.3, 0.6, 0.4, 0.1)],  # (x, y, w, h) as ratios
                "name": [(0.3, 0.3, 0.4, 0.08)],
                "date_of_birth": [(0.3, 0.7, 0.2, 0.08)]
            },
            "keywords": ["aadhaar", "uidai", "government of india"],
            "preprocessing": {
                "enhance_contrast": True,
                "sharpen": True,
                "remove_noise": False
            }
        },
        "passport": {
            "psm": 6,  # Uniform block of text
            "roi_fields": {
                "passport_number": [(0.6, 0.15, 0.3, 0.05)],
                "holders_name": [(0.3, 0.25, 0.4, 0.08)],
                "date_of_birth": [(0.3, 0.35, 0.2, 0.05)],
                "date_of_expiry": [(0.6, 0.4, 0.2, 0.05)],
                "place_of_issue": [(0.3, 0.45, 0.4, 0.08)]
            },
            "keywords": ["passport", "republic of india"],
            "preprocessing": {
                "enhance_contrast": True,
                "sharpen": True,
                "remove_noise": True
            }
        },
        "warranty_document": {
            "psm": 6,  # Uniform block
            "roi_fields": {
                "product_name": [(0.2, 0.2, 0.6, 0.1)],
                "serial_number": [(0.2, 0.4, 0.3, 0.08)],
                "purchase_date": [(0.6, 0.4, 0.3, 0.08)],
                "warranty_period": [(0.2, 0.6, 0.6, 0.1)]
            },
            "keywords": ["warranty", "certificate", "guarantee"],
            "preprocessing": {
                "enhance_contrast": True,
                "sharpen": False,
                "remove_noise": False
            }
        },
        "tax_document": {
            "psm": 6,  # Uniform block
            "roi_fields": {
                "pan_number": [(0.3, 0.3, 0.4, 0.08)],
                "name": [(0.3, 0.5, 0.4, 0.08)],
                "date_of_birth": [(0.3, 0.7, 0.2, 0.08)]
            },
            "keywords": ["pan", "permanent account number", "income tax"],
            "preprocessing": {
                "enhance_contrast": True,
                "sharpen": True,
                "remove_noise": False
            }
        }
    }
    
    def __init__(self, config: OCRConfig):
        self.config = config
        logger.info("DocumentAwareOCR initialized")
    
    def extract(self, image_path: str, document_type: str) -> Dict[str, Any]:
        """
        Extract text using document-aware processing
        
        Returns:
            Dict with extracted text, confidence, and field-specific results
        """
        start_time = time.time()
        
        try:
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            # Get document configuration
            doc_config = self.DOCUMENT_CONFIGS.get(document_type, {})
            
            # Preprocess based on document type
            processed_img = self._preprocess_for_document(img, doc_config)
            
            # Perform full document OCR first
            full_result = self._perform_ocr(processed_img, doc_config.get("psm", 6))
            
            # Extract specific fields using ROI
            field_results = self._extract_fields_with_roi(
                img, 
                document_type, 
                doc_config.get("roi_fields", {})
            )
            
            # Combine results
            result = {
                "text": full_result["text"],
                "confidence": full_result["confidence"],
                "words": full_result.get("words", []),
                "fields": field_results,
                "document_type": document_type,
                "processing_time": time.time() - start_time,
                "roi_count": len(field_results)
            }
            
            # Calculate field-level confidence
            if field_results:
                field_confidences = [
                    f.get("confidence", 0) 
                    for f in field_results.values() 
                    if f.get("confidence")
                ]
                if field_confidences:
                    result["field_confidence"] = sum(field_confidences) / len(field_confidences)
            
            logger.info(f"Document-aware OCR completed for {document_type} in {result['processing_time']:.2f}s")
            
            return result
            
        except Exception as e:
            logger.error(f"Document-aware OCR failed: {str(e)}")
            return {
                "text": "",
                "confidence": 0,
                "fields": {},
                "error": str(e),
                "processing_time": time.time() - start_time
            }
    
    def _preprocess_for_document(self, img: np.ndarray, doc_config: Dict) -> np.ndarray:
        """Apply document-specific preprocessing"""
        # Convert to grayscale
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()
        
        # Get preprocessing settings
        prep = doc_config.get("preprocessing", {})
        
        # Enhance contrast
        if prep.get("enhance_contrast", False):
            # Use CLAHE (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
            gray = clahe.apply(gray)
        
        # Sharpen
        if prep.get("sharpen", False):
            kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
            gray = cv2.filter2D(gray, -1, kernel)
        
        # Noise removal
        if prep.get("remove_noise", False):
            gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
        return gray
    
    def _perform_ocr(self, img: np.ndarray, psm: int) -> Dict[str, Any]:
        """Perform OCR with specific PSM mode"""
        config = f'--psm {psm} -c tessedit_create_hocr=1 --oem 3'
        
        # Get detailed OCR data
        data = pytesseract.image_to_data(
            img,
            config=config,
            output_type=pytesseract.Output.DICT
        )
        
        # Get text
        text = pytesseract.image_to_string(img, config=config)
        
        # Process words with confidence
        words = []
        confidences = []
        
        for i in range(len(data['text'])):
            word_text = data['text'][i].strip()
            if word_text and int(data['conf'][i]) > 0:
                words.append({
                    "text": word_text,
                    "confidence": int(data['conf'][i]),
                    "bbox": (
                        data['left'][i],
                        data['top'][i],
                        data['left'][i] + data['width'][i],
                        data['top'][i] + data['height'][i]
                    )
                })
                confidences.append(int(data['conf'][i]))
        
        # Calculate confidence
        overall_confidence = np.mean(confidences) if confidences else 0
        
        return {
            "text": text,
            "confidence": overall_confidence,
            "words": words
        }
    
    def _extract_fields_with_roi(self, 
                                img: np.ndarray, 
                                document_type: str, 
                                roi_fields: Dict) -> Dict[str, Any]:
        """Extract specific fields using ROI detection"""
        if not roi_fields:
            return {}
        
        field_results = {}
        
        for field_name, roi_list in roi_fields.items():
            best_result = None
            best_confidence = 0
            
            for roi in roi_list:
                # Convert relative coordinates to absolute
                h, w = img.shape[:2]
                x = int(roi[0] * w)
                y = int(roi[1] * h)
                roi_w = int(roi[2] * w)
                roi_h = int(roi[3] * h)
                
                # Extract ROI
                roi_img = img[y:y+h, x:x+w]
                
                # OCR on ROI
                roi_result = self._ocr_roi(roi_img, field_name)
                
                # Keep best result
                if roi_result["confidence"] > best_confidence:
                    best_result = roi_result
                    best_confidence = roi_result["confidence"]
            
            if best_result:
                field_results[field_name] = best_result
        
        return field_results
    
    def _ocr_roi(self, roi_img: np.ndarray, field_name: str) -> Dict[str, Any]:
        """Perform OCR on a specific ROI"""
        # Preprocess ROI
        roi_gray = cv2.cvtColor(roi_img, cv2.COLOR_BGR2RGB) if len(roi_img.shape) == 3 else roi_img
        
        # Enhance ROI
        roi_gray = cv2.resize(roi_gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        
        # Use appropriate PSM for field type
        if field_name in ["aadhaar_number", "pan_number", "passport_number"]:
            psm = 7  # Single line
        elif field_name in ["date_of_birth", "date_of_expiry", "purchase_date"]:
            psm = 7  # Single line
        else:
            psm = 6  # Uniform block
        
        # Perform OCR
        config = f'--psm {psm} -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ/ -'
        
        try:
            text = pytesseract.image_to_string(roi_gray, config=config).strip()
            
            # Get confidence
            data = pytesseract.image_to_data(
                roi_gray, 
                config=config, 
                output_type=pytesseract.Output.DICT
            )
            
            confidences = [int(c) for c in data['conf'] if int(c) > 0]
            confidence = np.mean(confidences) if confidences else 0
            
            # Validate based on field type
            validation = self._validate_field(text, field_name)
            
            return {
                "value": text,
                "confidence": confidence,
                "validation": validation,
                "roi_size": roi_img.shape[:2]
            }
            
        except Exception as e:
            logger.error(f"ROI OCR failed for {field_name}: {str(e)}")
            return {
                "value": "",
                "confidence": 0,
                "validation": {"status": "error", "message": str(e)}
            }
    
    def _validate_field(self, value: str, field_name: str) -> Dict[str, Any]:
        """Validate extracted field value"""
        validation = {"status": "unknown"}
        
        # Remove extra spaces
        value = re.sub(r'\s+', '', value)
        
        # Field-specific validation
        if field_name == "aadhaar_number":
            if re.match(r'^\d{12}$', value):
                validation = {"status": "valid", "type": "12_digit"}
            elif len(value) == 12 and value.isdigit():
                validation = {"status": "valid", "type": "12_digit_no_spaces"}
            else:
                validation = {"status": "invalid", "reason": "Not 12 digits"}
                
        elif field_name == "pan_number":
            if re.match(r'^[A-Z]{5}[0-9]{4}[A-Z]$', value):
                validation = {"status": "valid"}
            else:
                validation = {"status": "invalid", "reason": "Invalid PAN format"}
                
        elif field_name == "passport_number":
            if re.match(r'^[A-Z][0-9]{7}$', value):
                validation = {"status": "valid"}
            else:
                validation = {"status": "invalid", "reason": "Invalid passport format"}
                
        elif field_name.endswith("date"):
            # Check date formats
            if re.match(r'^\d{2}[/-]\d{2}[/-]\d{4}$', value):
                validation = {"status": "valid", "format": "dd/mm/yyyy"}
            else:
                validation = {"status": "invalid", "reason": "Invalid date format"}
        
        return validation
    
    def detect_document_type(self, image_path: str) -> Optional[str]:
        """
        Detect document type from image content
        Uses keyword matching and layout analysis
        """
        try:
            # Quick OCR for keywords
            img = cv2.imread(image_path)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Extract text with PSM 11 (sparse text)
            text = pytesseract.image_to_string(gray, config='--psm 11').lower()
            
            # Score each document type
            scores = {}
            for doc_type, config in self.DOCUMENT_CONFIGS.items():
                score = 0
                for keyword in config.get("keywords", []):
                    if keyword in text:
                        score += 1
                scores[doc_type] = score
            
            # Return best match
            if scores:
                best_type = max(scores, key=scores.get)
                if scores[best_type] > 0:
                    return best_type
            
            return None
            
        except Exception as e:
            logger.error(f"Document type detection failed: {str(e)}")
            return None
    
    def get_roi_visualization(self, 
                             image_path: str, 
                             document_type: str) -> np.ndarray:
        """Generate visualization with ROI boxes"""
        img = cv2.imread(image_path)
        if img is None:
            return None
        
        doc_config = self.DOCUMENT_CONFIGS.get(document_type, {})
        roi_fields = doc_config.get("roi_fields", {})
        
        h, w = img.shape[:2]
        
        # Draw ROI boxes
        for field_name, roi_list in roi_fields.items():
            color = (0, 255, 0)  # Green
            for roi in roi_list:
                x = int(roi[0] * w)
                y = int(roi[1] * h)
                roi_w = int(roi[2] * w)
                roi_h = int(roi[3] * h)
                
                cv2.rectangle(img, (x, y), (x + roi_w, y + roi_h), color, 2)
                cv2.putText(img, field_name, (x, y - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        
        return img
