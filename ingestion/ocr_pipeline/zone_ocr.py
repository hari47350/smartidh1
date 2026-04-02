"""
Zone-based OCR Module

Phase 2: Performs OCR on predefined zones with photo masking and field validation.
"""

import logging
import cv2
import numpy as np
import re
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import time

logger = logging.getLogger(__name__)


class ZoneOCR:
    """
    Phase 2: Zone-based OCR
    
    Extracts text from predefined zones with:
    - Photo masking
    - Zone-specific OCR configurations
    - Pattern-based field validation
    """
    
    # Zone OCR configurations
    ZONE_CONFIGS = {
        "identity": {
            "name": "Primary Identity Zone",
            "psm": 6,  # Single uniform block of text
            "oem": 3,
            "lang": "eng",
            "char_whitelist": "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz ",
            "fields": {
                "name": {
                    "pattern": r"^[A-Za-z\s]{2,50}$",
                    "description": "Full Name"
                },
                "father_name": {
                    "pattern": r"^[A-Za-z\s]{2,50}$",
                    "description": "Father's Name"
                },
                "dob": {
                    "pattern": r"^\d{2}[-/]\d{2}[-/]\d{4}$|^\d{4}[-/]\d{2}[-/]\d{2}$",
                    "description": "Date of Birth"
                }
            }
        },
        "id_number": {
            "name": "ID Number Zone",
            "psm": 7,  # Single text line
            "oem": 3,
            "lang": "eng",
            "char_whitelist": "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ ",
            "fields": {
                "pan": {
                    "pattern": r"[A-Z]{5}[0-9]{4}[A-Z]",
                    "description": "PAN Number"
                },
                "aadhaar": {
                    "pattern": r"\d{4}\s\d{4}\s\d{4}",
                    "description": "Aadhaar Number"
                },
                "dl": {
                    "pattern": r"[A-Z]{2}\d{2}\s\d{11}",
                    "description": "Driving License"
                }
            }
        },
        "footer": {
            "name": "Footer / Authority Zone",
            "psm": 6,  # Single uniform block
            "oem": 3,
            "lang": "eng",
            "char_whitelist": "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz ",
            "fields": {
                "authority": {
                    "pattern": r".+",
                    "description": "Issuing Authority"
                }
            }
        }
    }
    
    def __init__(self, config: Dict[str, Any], dump_dir: str = "./image_dumps/"):
        self.config = config
        self.dump_dir = Path(dump_dir)
        self.dump_dir.mkdir(exist_ok=True)
        
        self.enabled = config.get("enabled", True)
        self.mask_photo = config.get("mask_photo", True)
        self.validate_fields = config.get("validate_fields", True)
        
        logger.info(f"Zone OCR initialized: enabled={self.enabled}")
    
    def process_zones(self, image_path: str, layout_zones: Dict[str, Any], processing_id: str) -> Dict[str, Any]:
        """
        Phase 2: Zone-based OCR
        
        Args:
            image_path: Path to canonicalized image
            layout_zones: Zone definitions from Phase 1
            processing_id: Unique ID for this processing request
            
        Returns:
            Dict with OCR results and validated fields
        """
        start_time = time.time()
        
        if not self.enabled:
            logger.info("Zone OCR disabled")
            return self._create_result(
                success=True,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error="Zone OCR disabled"
            )
        
        try:
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            # Step 1: Mask photo if detected in Phase 1
            photo_masked_img = self._mask_photo_if_needed(img, processing_id)
            
            # Step 2: Extract zones
            zone_images = self._extract_zones(photo_masked_img, layout_zones, processing_id)
            
            # Step 3: OCR per zone
            zone_ocr_results = self._ocr_zones(zone_images, processing_id)
            
            # Step 4: Validate fields
            validated_fields = self._validate_fields(zone_ocr_results, processing_id)
            
            # Step 5: Combine all text
            combined_text = self._combine_text(zone_ocr_results)
            
            result = self._create_result(
                success=True,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                zone_results=zone_ocr_results,
                validated_fields=validated_fields,
                combined_text=combined_text,
                overall_confidence=self._calculate_overall_confidence(zone_ocr_results)
            )
            
            logger.info(f"Zone OCR completed in {result['processing_time']:.3f}s")
            return result
            
        except Exception as e:
            logger.error(f"Zone OCR failed: {str(e)}")
            return self._create_result(
                success=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error=str(e)
            )
    
    def _mask_photo_if_needed(self, img: np.ndarray, processing_id: str) -> np.ndarray:
        """Mask photo region if needed"""
        if not self.mask_photo:
            return img
        
        height, width = img.shape[:2]
        
        # Mask left 1/3 (photo region)
        mask = np.zeros(img.shape[:2], dtype=np.uint8)
        mask[:, :width//3] = 255
        
        # Apply mask (set photo region to white)
        masked_img = img.copy()
        masked_img[mask > 0] = [255, 255, 255]
        
        # Save masked image
        if self.dump_dir:
            masked_path = self.dump_dir / f"phase2_photo_masked_{processing_id}.png"
            cv2.imwrite(str(masked_path), masked_img)
        
        logger.info("Photo masked for zone OCR")
        return masked_img
    
    def _extract_zones(self, img: np.ndarray, layout_zones: Dict[str, Any], processing_id: str) -> Dict[str, np.ndarray]:
        """Extract zone images based on layout definitions"""
        zone_images = {}
        
        for zone_name, zone_data in layout_zones.items():
            coords = zone_data["coordinates"]
            
            # Extract zone
            zone_img = img[
                coords["y"]:coords["y"] + coords["height"],
                coords["x"]:coords["x"] + coords["width"]
            ]
            
            zone_images[zone_name] = zone_img
            
            # Save zone image
            if self.dump_dir:
                zone_path = self.dump_dir / f"phase2_zone_{zone_name}_{processing_id}.png"
                cv2.imwrite(str(zone_path), zone_img)
        
        return zone_images
    
    def _ocr_zones(self, zone_images: Dict[str, np.ndarray], processing_id: str) -> Dict[str, Dict[str, Any]]:
        """Run OCR on each zone with specific configurations"""
        results = {}
        
        try:
            import pytesseract
            
            for zone_name, zone_img in zone_images.items():
                zone_config = self.ZONE_CONFIGS.get(zone_name, {})
                
                # Build Tesseract configuration
                psm = zone_config.get("psm", 6)
                oem = zone_config.get("oem", 3)
                lang = zone_config.get("lang", "eng")
                char_whitelist = zone_config.get("char_whitelist", "")
                
                config_parts = [
                    f'--psm {psm}',
                    f'--oem {oem}',
                    f'-l {lang}'
                ]
                
                if char_whitelist:
                    config_parts.append(f'-c tessedit_char_whitelist={char_whitelist}')
                
                config = ' '.join(config_parts)
                
                # Run OCR
                text = pytesseract.image_to_string(zone_img, config=config).strip()
                
                # Get detailed data including confidence
                data = pytesseract.image_to_data(zone_img, config=config, output_type=pytesseract.Output.DICT)
                
                # Calculate confidence (excluding -1 values)
                confidences = [int(c) for c in data['conf'] if int(c) > 0]
                avg_confidence = np.mean(confidences) if confidences else 0
                
                # Get word-level data
                words = []
                for i in range(len(data['text'])):
                    if int(data['conf'][i]) > 0:
                        words.append({
                            'text': data['text'][i],
                            'confidence': int(data['conf'][i]),
                            'bbox': (
                                data['left'][i],
                                data['top'][i],
                                data['width'][i],
                                data['height'][i]
                            )
                        })
                
                results[zone_name] = {
                    "text": text,
                    "confidence": avg_confidence,
                    "words": words,
                    "config": zone_config,
                    "zone_name": zone_name
                }
                
                logger.info(f"Zone {zone_name}: confidence={avg_confidence:.1f}%, words={len(words)}")
                
        except ImportError:
            logger.error("pytesseract not available for zone OCR")
            for zone_name in zone_images:
                results[zone_name] = {
                    "text": "",
                    "confidence": 0,
                    "words": [],
                    "error": "pytesseract not available"
                }
        
        return results
    
    def _validate_fields(self, zone_ocr_results: Dict[str, Dict[str, Any]], processing_id: str) -> Dict[str, Any]:
        """Validate extracted fields against patterns"""
        if not self.validate_fields:
            return {}
        
        validated = {}
        
        for zone_name, result in zone_ocr_results.items():
            zone_config = self.ZONE_CONFIGS.get(zone_name, {})
            field_configs = zone_config.get("fields", {})
            text = result.get("text", "")
            
            zone_validated = {}
            
            for field_name, field_config in field_configs.items():
                pattern = field_config.get("pattern", "")
                description = field_config.get("description", "")
                
                # Try to extract field value
                if field_name == "name":
                    # For name, take the longest alphabetic line
                    lines = [line.strip() for line in text.split('\n') if line.strip()]
                    lines = [line for line in lines if re.match(r'^[A-Za-z\s]+$', line)]
                    match = max(lines, key=len) if lines else None
                elif field_name == "dob":
                    # Try multiple date formats
                    date_patterns = [
                        r'\d{2}[-/]\d{2}[-/]\d{4}',
                        r'\d{4}[-/]\d{2}[-/]\d{2}',
                        r'\d{2}-\d{2}-\d{4}',
                        r'\d{4}-\d{2}-\d{2}'
                    ]
                    match = None
                    for p in date_patterns:
                        m = re.search(p, text)
                        if m:
                            match = m.group(0)
                            break
                else:
                    # Standard regex match
                    match = re.search(pattern, text)
                
                if match:
                    value = match.group(0) if isinstance(match, re.Match) else match
                    zone_validated[field_name] = {
                        "value": value,
                        "valid": True,
                        "pattern": pattern,
                        "description": description
                    }
                    logger.info(f"Field {field_name} validated: {value}")
                else:
                    zone_validated[field_name] = {
                        "value": None,
                        "valid": False,
                        "pattern": pattern,
                        "description": description
                    }
                    logger.debug(f"Field {field_name} not found in text")
            
            validated[zone_name] = zone_validated
        
        return validated
    
    def _combine_text(self, zone_ocr_results: Dict[str, Dict[str, Any]]) -> str:
        """Combine text from all zones"""
        combined_parts = []
        
        # Order zones logically
        zone_order = ["identity", "id_number", "footer"]
        
        for zone_name in zone_order:
            if zone_name in zone_ocr_results:
                text = zone_ocr_results[zone_name].get("text", "")
                if text.strip():
                    combined_parts.append(text.strip())
        
        return '\n'.join(combined_parts)
    
    def _calculate_overall_confidence(self, zone_ocr_results: Dict[str, Dict[str, Any]]) -> float:
        """Calculate overall confidence from all zones"""
        confidences = []
        
        for zone_name, result in zone_ocr_results.items():
            conf = result.get("confidence", 0)
            if conf > 0:
                confidences.append(conf)
        
        return np.mean(confidences) if confidences else 0
    
    def _create_result(self, success: bool, processing_time: float, processing_id: str, **kwargs) -> Dict[str, Any]:
        """Create result dictionary"""
        result = {
            "success": success,
            "processing_time": processing_time,
            "processing_id": processing_id,
            **kwargs
        }
        return result
