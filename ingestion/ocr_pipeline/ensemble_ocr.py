"""
OCR Pipeline - Phase 4: Multi-OCR Ensemble

Combines multiple OCR engines for improved accuracy:
- Tesseract OCR
- PaddleOCR (optional)
- EasyOCR (optional)
- Voting mechanism for consensus
- Confidence-weighted merging
"""

import cv2
import numpy as np
import logging
import time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from collections import Counter
import re

from .config import OCRConfig

logger = logging.getLogger(__name__)


@dataclass
class OCRResult:
    """Result from a single OCR engine"""
    engine: str
    text: str
    confidence: float
    words: List[Dict[str, Any]]
    processing_time: float
    success: bool
    error: Optional[str] = None


class TesseractEngine:
    """Tesseract OCR engine wrapper"""
    
    def __init__(self):
        self.name = "tesseract"
        self.available = self._check_availability()
    
    def _check_availability(self) -> bool:
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False
    
    def extract(self, image: np.ndarray, config: str = "--psm 6 --oem 3") -> OCRResult:
        """Extract text using Tesseract"""
        start_time = time.time()
        
        try:
            import pytesseract
            
            # Get detailed data
            data = pytesseract.image_to_data(
                image,
                config=config,
                output_type=pytesseract.Output.DICT
            )
            
            # Extract text
            text = pytesseract.image_to_string(image, config=config)
            
            # Process words
            words = []
            confidences = []
            
            for i in range(len(data['text'])):
                word_text = data['text'][i].strip()
                conf = int(data['conf'][i])
                
                if word_text and conf > 0:
                    words.append({
                        "text": word_text,
                        "confidence": conf,
                        "bbox": (data['left'][i], data['top'][i], 
                                data['width'][i], data['height'][i])
                    })
                    confidences.append(conf)
            
            avg_confidence = np.mean(confidences) if confidences else 0
            
            return OCRResult(
                engine=self.name,
                text=text.strip(),
                confidence=avg_confidence,
                words=words,
                processing_time=time.time() - start_time,
                success=True
            )
            
        except Exception as e:
            logger.error(f"Tesseract extraction failed: {str(e)}")
            return OCRResult(
                engine=self.name,
                text="",
                confidence=0,
                words=[],
                processing_time=time.time() - start_time,
                success=False,
                error=str(e)
            )


class PaddleOCREngine:
    """PaddleOCR engine wrapper"""
    
    def __init__(self):
        self.name = "paddleocr"
        self.available = self._check_availability()
        self.ocr = None
    
    def _check_availability(self) -> bool:
        try:
            from paddleocr import PaddleOCR
            return True
        except ImportError:
            logger.info("PaddleOCR not installed, skipping")
            return False
    
    def _initialize(self):
        """Lazy initialization of PaddleOCR"""
        if self.ocr is None and self.available:
            try:
                from paddleocr import PaddleOCR
                self.ocr = PaddleOCR(
                    use_angle_cls=True,
                    lang='en',
                    show_log=False,
                    use_gpu=False
                )
            except Exception as e:
                logger.error(f"PaddleOCR initialization failed: {str(e)}")
                self.available = False
    
    def extract(self, image: np.ndarray) -> OCRResult:
        """Extract text using PaddleOCR"""
        start_time = time.time()
        
        if not self.available:
            return OCRResult(
                engine=self.name,
                text="",
                confidence=0,
                words=[],
                processing_time=time.time() - start_time,
                success=False,
                error="PaddleOCR not available"
            )
        
        try:
            self._initialize()
            
            # Run OCR
            result = self.ocr.ocr(image, cls=True)
            
            if not result or not result[0]:
                return OCRResult(
                    engine=self.name,
                    text="",
                    confidence=0,
                    words=[],
                    processing_time=time.time() - start_time,
                    success=True
                )
            
            # Process results
            words = []
            texts = []
            confidences = []
            
            for line in result[0]:
                bbox = line[0]
                text = line[1][0]
                conf = line[1][1] * 100  # Convert to percentage
                
                texts.append(text)
                confidences.append(conf)
                words.append({
                    "text": text,
                    "confidence": conf,
                    "bbox": bbox
                })
            
            full_text = " ".join(texts)
            avg_confidence = np.mean(confidences) if confidences else 0
            
            return OCRResult(
                engine=self.name,
                text=full_text,
                confidence=avg_confidence,
                words=words,
                processing_time=time.time() - start_time,
                success=True
            )
            
        except Exception as e:
            logger.error(f"PaddleOCR extraction failed: {str(e)}")
            return OCRResult(
                engine=self.name,
                text="",
                confidence=0,
                words=[],
                processing_time=time.time() - start_time,
                success=False,
                error=str(e)
            )


class EasyOCREngine:
    """EasyOCR engine wrapper"""
    
    def __init__(self):
        self.name = "easyocr"
        self.available = self._check_availability()
        self.reader = None
    
    def _check_availability(self) -> bool:
        try:
            import easyocr
            return True
        except ImportError:
            logger.info("EasyOCR not installed, skipping")
            return False
    
    def _initialize(self):
        """Lazy initialization of EasyOCR"""
        if self.reader is None and self.available:
            try:
                import easyocr
                self.reader = easyocr.Reader(['en'], gpu=False)
            except Exception as e:
                logger.error(f"EasyOCR initialization failed: {str(e)}")
                self.available = False
    
    def extract(self, image: np.ndarray) -> OCRResult:
        """Extract text using EasyOCR"""
        start_time = time.time()
        
        if not self.available:
            return OCRResult(
                engine=self.name,
                text="",
                confidence=0,
                words=[],
                processing_time=time.time() - start_time,
                success=False,
                error="EasyOCR not available"
            )
        
        try:
            self._initialize()
            
            # Run OCR
            result = self.reader.readtext(image)
            
            if not result:
                return OCRResult(
                    engine=self.name,
                    text="",
                    confidence=0,
                    words=[],
                    processing_time=time.time() - start_time,
                    success=True
                )
            
            # Process results
            words = []
            texts = []
            confidences = []
            
            for detection in result:
                bbox = detection[0]
                text = detection[1]
                conf = detection[2] * 100  # Convert to percentage
                
                texts.append(text)
                confidences.append(conf)
                words.append({
                    "text": text,
                    "confidence": conf,
                    "bbox": bbox
                })
            
            full_text = " ".join(texts)
            avg_confidence = np.mean(confidences) if confidences else 0
            
            return OCRResult(
                engine=self.name,
                text=full_text,
                confidence=avg_confidence,
                words=words,
                processing_time=time.time() - start_time,
                success=True
            )
            
        except Exception as e:
            logger.error(f"EasyOCR extraction failed: {str(e)}")
            return OCRResult(
                engine=self.name,
                text="",
                confidence=0,
                words=[],
                processing_time=time.time() - start_time,
                success=False,
                error=str(e)
            )


class EnsembleOCR:
    """Multi-OCR ensemble with voting and confidence weighting"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        
        # Initialize engines
        self.engines = {
            "tesseract": TesseractEngine(),
            "paddleocr": PaddleOCREngine(),
            "easyocr": EasyOCREngine()
        }
        
        # Get available engines
        self.available_engines = [
            name for name, engine in self.engines.items() 
            if engine.available
        ]
        
        logger.info(f"Ensemble OCR initialized with engines: {self.available_engines}")
    
    def extract(self, image_path: str) -> Dict[str, Any]:
        """
        Extract text using multiple OCR engines and combine results
        """
        start_time = time.time()
        
        try:
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            # Convert to grayscale for some engines
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Run all available engines
            results = {}
            for engine_name in self.available_engines:
                engine = self.engines[engine_name]
                
                if engine_name == "tesseract":
                    result = engine.extract(gray)
                else:
                    result = engine.extract(img)
                
                results[engine_name] = result
                logger.info(f"{engine_name}: conf={result.confidence:.1f}, time={result.processing_time:.2f}s")
            
            # Combine results
            combined = self._combine_results(results)
            combined["processing_time"] = time.time() - start_time
            combined["engines_used"] = list(results.keys())
            
            return combined
            
        except Exception as e:
            logger.error(f"Ensemble OCR failed: {str(e)}")
            return {
                "success": False,
                "text": "",
                "confidence": 0,
                "error": str(e),
                "processing_time": time.time() - start_time
            }
    
    def _combine_results(self, results: Dict[str, OCRResult]) -> Dict[str, Any]:
        """Combine results from multiple engines"""
        successful_results = [r for r in results.values() if r.success and r.text]
        
        if not successful_results:
            return {
                "success": False,
                "text": "",
                "confidence": 0,
                "method": "none"
            }
        
        # If only one engine succeeded, use its result
        if len(successful_results) == 1:
            result = successful_results[0]
            return {
                "success": True,
                "text": result.text,
                "confidence": result.confidence,
                "method": "single",
                "engine": result.engine
            }
        
        # Multiple results - use voting and confidence weighting
        
        # Method 1: Select highest confidence result
        best_result = max(successful_results, key=lambda r: r.confidence)
        
        # Method 2: Word-level voting for critical fields
        voted_fields = self._vote_on_fields(successful_results)
        
        # Method 3: Confidence-weighted combination
        weighted_confidence = sum(
            r.confidence * r.confidence for r in successful_results
        ) / sum(r.confidence for r in successful_results)
        
        return {
            "success": True,
            "text": best_result.text,
            "confidence": weighted_confidence,
            "method": "ensemble",
            "best_engine": best_result.engine,
            "voted_fields": voted_fields,
            "engine_results": {
                r.engine: {
                    "confidence": r.confidence,
                    "text_length": len(r.text),
                    "word_count": len(r.words)
                }
                for r in successful_results
            }
        }
    
    def _vote_on_fields(self, results: List[OCRResult]) -> Dict[str, Any]:
        """Vote on specific field patterns across engines"""
        voted_fields = {}
        
        # Patterns to look for
        patterns = {
            "aadhaar": r'\d{4}\s*\d{4}\s*\d{4}',
            "pan": r'[A-Z]{5}[0-9]{4}[A-Z]',
            "passport": r'[A-Z][0-9]{7}',
            "date": r'\d{2}[/-]\d{2}[/-]\d{4}',
            "phone": r'[6-9]\d{9}'
        }
        
        for field_name, pattern in patterns.items():
            matches = []
            
            for result in results:
                found = re.findall(pattern, result.text)
                for match in found:
                    matches.append({
                        "value": match,
                        "engine": result.engine,
                        "confidence": result.confidence
                    })
            
            if matches:
                # Count occurrences
                value_counts = Counter(m["value"] for m in matches)
                most_common = value_counts.most_common(1)[0]
                
                # Get confidence for most common value
                confidences = [
                    m["confidence"] for m in matches 
                    if m["value"] == most_common[0]
                ]
                
                voted_fields[field_name] = {
                    "value": most_common[0],
                    "votes": most_common[1],
                    "total_engines": len(results),
                    "confidence": np.mean(confidences),
                    "unanimous": most_common[1] == len(results)
                }
        
        return voted_fields
    
    def extract_with_fallback(self, image_path: str) -> Dict[str, Any]:
        """
        Extract with fallback strategy - try engines in order of reliability
        """
        start_time = time.time()
        
        try:
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Try engines in order
            engine_order = ["tesseract", "paddleocr", "easyocr"]
            
            for engine_name in engine_order:
                if engine_name not in self.available_engines:
                    continue
                
                engine = self.engines[engine_name]
                
                if engine_name == "tesseract":
                    result = engine.extract(gray)
                else:
                    result = engine.extract(img)
                
                # Check if result is good enough
                if result.success and result.confidence >= self.config.phase_4_confidence_threshold:
                    return {
                        "success": True,
                        "text": result.text,
                        "confidence": result.confidence,
                        "engine": engine_name,
                        "method": "fallback",
                        "processing_time": time.time() - start_time
                    }
            
            # No engine met threshold, use best result
            best = None
            for engine_name in engine_order:
                if engine_name not in self.available_engines:
                    continue
                
                engine = self.engines[engine_name]
                if engine_name == "tesseract":
                    result = engine.extract(gray)
                else:
                    result = engine.extract(img)
                
                if result.success and (best is None or result.confidence > best.confidence):
                    best = result
            
            if best:
                return {
                    "success": True,
                    "text": best.text,
                    "confidence": best.confidence,
                    "engine": best.engine,
                    "method": "best_available",
                    "processing_time": time.time() - start_time
                }
            
            return {
                "success": False,
                "text": "",
                "confidence": 0,
                "error": "All engines failed",
                "processing_time": time.time() - start_time
            }
            
        except Exception as e:
            logger.error(f"Fallback extraction failed: {str(e)}")
            return {
                "success": False,
                "text": "",
                "confidence": 0,
                "error": str(e),
                "processing_time": time.time() - start_time
            }
