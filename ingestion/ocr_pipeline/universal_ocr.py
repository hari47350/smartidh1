"""
OCR Pipeline - Phase 1: Universal OCR

Fast OCR processing for clear documents using Tesseract with minimal preprocessing.
Optimized for speed and good accuracy on high-quality images.
"""

import cv2
import numpy as np
import pytesseract
import logging
import time
from typing import Dict, List, Optional, Tuple
from PIL import Image

from .config import OCRConfig

logger = logging.getLogger(__name__)


class UniversalOCR:
    """Fast OCR processing for clear documents"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        self.psm_mode = config.phase_1_psm_mode
        
        # Configure Tesseract
        self.tesseract_config = f'--psm {self.psm_mode} -c tessedit_create_hocr=1 --oem 3'
        
        logger.info(f"UniversalOCR initialized with PSM mode: {self.psm_mode}")
    
    def extract(self, image_path: str) -> Dict[str, Any]:
        """
        Extract text from image using fast OCR
        
        Returns:
            Dict containing:
            - text: Extracted text
            - confidence: Overall confidence score
            - words: List of words with positions and confidence
            - hocr: HOCR output (if needed)
        """
        start_time = time.time()
        
        try:
            # Load and preprocess image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            processed = self._preprocess(img)
            
            # Perform OCR
            ocr_result = self._perform_ocr(processed)
            
            # Post-process results
            result = self._post_process(ocr_result)
            
            # Add timing
            result["processing_time"] = time.time() - start_time
            
            logger.debug(f"OCR completed in {result['processing_time']:.2f}s")
            
            return result
            
        except Exception as e:
            logger.error(f"OCR extraction failed: {str(e)}")
            return {
                "text": "",
                "confidence": 0,
                "words": [],
                "error": str(e),
                "processing_time": time.time() - start_time
            }
    
    def _preprocess(self, img: np.ndarray) -> np.ndarray:
        """Minimal preprocessing for speed"""
        h, w = img.shape[:2]
        
        # Convert to grayscale
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()
        
        # Resize if too large (for performance)
        max_dimension = 2000
        if max(h, w) > max_dimension:
            scale = max_dimension / max(h, w)
            new_h, new_w = int(h * scale), int(w * scale)
            gray = cv2.resize(gray, (new_w, new_h), interpolation=cv2.INTER_AREA)
            logger.debug(f"Resized image to {new_w}x{new_h}")
        
        # Basic contrast enhancement if needed
        # Check if image is too dark or too light
        mean_brightness = np.mean(gray)
        if mean_brightness < 100:
            # Too dark - brighten
            gray = cv2.convertScaleAbs(gray, alpha=1.2, beta=20)
        elif mean_brightness > 180:
            # Too light - darken
            gray = cv2.convertScaleAbs(gray, alpha=0.9, beta=-10)
        
        return gray
    
    def _perform_ocr(self, img: np.ndarray) -> Dict:
        """Perform OCR using Tesseract"""
        # Get detailed OCR data with confidence
        data = pytesseract.image_to_data(
            img,
            config=self.tesseract_config,
            output_type=pytesseract.Output.DICT
        )
        
        # Get raw text
        text = pytesseract.image_to_string(img, config=self.tesseract_config)
        
        # Get HOCR if needed (for debugging)
        hocr = None
        if self.config.debug_mode:
            try:
                hocr = pytesseract.image_to_hocr(img, config=self.tesseract_config)
            except:
                pass
        
        return {
            "data": data,
            "text": text,
            "hocr": hocr
        }
    
    def _post_process(self, ocr_result: Dict) -> Dict[str, Any]:
        """Post-process OCR results"""
        data = ocr_result["data"]
        raw_text = ocr_result["text"]
        
        # Extract words with confidence and positions
        words = []
        confidences = []
        
        for i in range(len(data['text'])):
            word_text = data['text'][i].strip()
            if word_text and int(data['conf'][i]) > 0:
                word_info = {
                    "text": word_text,
                    "confidence": int(data['conf'][i]),
                    "bbox": (
                        data['left'][i],
                        data['top'][i],
                        data['left'][i] + data['width'][i],
                        data['top'][i] + data['height'][i]
                    ),
                    "line_num": data['line_num'][i],
                    "word_num": data['word_num'][i]
                }
                words.append(word_info)
                confidences.append(int(data['conf'][i]))
        
        # Calculate overall confidence
        if confidences:
            # Weight by word length for more accurate confidence
            weighted_conf = sum(
                conf * len(word['text']) 
                for conf, word in zip(confidences, words)
            ) / sum(len(word['text']) for word in words)
            overall_confidence = min(100, weighted_conf)
        else:
            overall_confidence = 0
        
        # Clean up text
        cleaned_text = self._clean_text(raw_text)
        
        result = {
            "text": cleaned_text,
            "confidence": overall_confidence,
            "words": words,
            "word_count": len(words),
            "hocr": ocr_result.get("hocr")
        }
        
        # Add debug information if enabled
        if self.config.debug_mode:
            result["debug"] = {
                "raw_text": raw_text,
                "confidence_distribution": self._get_confidence_distribution(confidences),
                "average_word_confidence": np.mean(confidences) if confidences else 0
            }
        
        return result
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text"""
        # Remove excessive whitespace
        text = ' '.join(text.split())
        
        # Fix common OCR errors
        replacements = {
            '|': 'I',  # Common confusion
            '0': 'O',  # In certain contexts
            'l': '1',  # In certain contexts
        }
        
        # Apply replacements carefully (could be enhanced with context)
        # For now, just basic cleanup
        
        return text.strip()
    
    def _get_confidence_distribution(self, confidences: List[int]) -> Dict[str, int]:
        """Get distribution of confidence scores"""
        if not confidences:
            return {}
        
        distribution = {
            "high": sum(1 for c in confidences if c >= 80),
            "medium": sum(1 for c in confidences if 60 <= c < 80),
            "low": sum(1 for c in confidences if 40 <= c < 60),
            "very_low": sum(1 for c in confidences if c < 40)
        }
        
        return distribution
    
    def extract_with_roi(self, 
                        image_path: str, 
                        rois: List[Tuple[int, int, int, int]]) -> Dict[str, Any]:
        """
        Extract text from specific regions of interest
        
        Args:
            image_path: Path to image
            rois: List of bounding boxes (x, y, width, height)
            
        Returns:
            Dict with ROI-specific extractions
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Could not load image: {image_path}")
        
        results = {}
        
        for i, roi in enumerate(rois):
            x, y, w, h = roi
            
            # Extract ROI
            roi_img = img[y:y+h, x:x+w]
            
            # Process ROI
            processed = self._preprocess(roi_img)
            ocr_result = self._perform_ocr(processed)
            post_processed = self._post_process(ocr_result)
            
            results[f"roi_{i}"] = {
                "bbox": roi,
                "text": post_processed["text"],
                "confidence": post_processed["confidence"],
                "words": post_processed["words"]
            }
        
        return results
    
    def get_supported_languages(self) -> List[str]:
        """Get list of languages supported by Tesseract"""
        try:
            languages = pytesseract.get_languages(config='')
            return languages
        except Exception as e:
            logger.error(f"Failed to get supported languages: {str(e)}")
            return ['eng']  # Default to English
    
    def validate_tesseract(self) -> bool:
        """Validate Tesseract installation"""
        try:
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract version: {version}")
            return True
        except Exception as e:
            logger.error(f"Tesseract validation failed: {str(e)}")
            return False
