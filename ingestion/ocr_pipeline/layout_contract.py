"""
Layout Contract Module for Government ID Cards

Implements geometry validation, orientation normalization, and zone-based OCR
for standard government ID cards (PAN, Aadhaar, DL, Voter ID, etc.)
"""

import logging
import os
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any, Tuple, List, Optional
import time
import re

try:
    from PIL import Image, ImageDraw
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logging.warning("PIL/Pillow not available, some layout features disabled")

logger = logging.getLogger(__name__)


class LayoutContract:
    """
    Layout Contract for Government ID Cards
    
    Validates geometry, normalizes orientation, and defines OCR zones
    based on standard ID card layouts.
    """
    
    # Standard ID-1 card dimensions (ISO/IEC 7810)
    ID1_ASPECT_RATIO = 1.586  # 85.6mm × 53.98mm
    ASPECT_RATIO_TOLERANCE = 0.05  # ±5%
    
    # Zone definitions relative to photo block
    ZONES = {
        "identity": {
            "name": "Primary Identity Zone",
            "position": "right_of_photo",
            "psm": 6,  # Single uniform block of text
            "fields": ["name", "father_name", "dob"],
            "validation_rules": {
                "name": r"^[A-Za-z\s]{2,50}$",
                "father_name": r"^[A-Za-z\s]{2,50}$",
                "dob": r"^\d{2}[-/]\d{2}[-/]\d{4}$|^\d{4}[-/]\d{2}[-/]\d{2}$"
            }
        },
        "id_number": {
            "name": "ID Number Zone",
            "position": "center_upper",
            "psm": 7,  # Single text line
            "fields": ["id_number"],
            "validation_rules": {
                "pan": r"[A-Z]{5}[0-9]{4}[A-Z]",
                "aadhaar": r"\d{4}\s\d{4}\s\d{4}",
                "dl": r"[A-Z]{2}\d{2}\s\d{11}"
            }
        },
        "footer": {
            "name": "Footer / Authority Zone",
            "position": "bottom",
            "psm": 6,  # Single uniform block
            "fields": ["authority", "qr_text"],
            "validation_rules": {}
        }
    }
    
    def __init__(self, config: Dict[str, Any], dump_dir: str = "./image_dumps/"):
        self.config = config
        self.dump_dir = Path(dump_dir)
        self.dump_dir.mkdir(exist_ok=True)
        self.enabled = config.get("enabled", False)
        self.aspect_ratio_tolerance = config.get("aspect_ratio_tolerance", self.ASPECT_RATIO_TOLERANCE)
        self.require_horizontal = config.get("require_horizontal", True)
        self.mask_photo = config.get("mask_photo", True)
        
        logger.info(f"Layout Contract initialized: enabled={self.enabled}")
    
    def process_layout(self, image_path: str, processing_id: str) -> Dict[str, Any]:
        """
        Phase 1: Geometry & Layout Validation
        
        Args:
            image_path: Path to input image (already canonicalized)
            processing_id: Unique ID for this processing request
            
        Returns:
            Dict with layout validation results
        """
        start_time = time.time()
        
        if not self.enabled:
            logger.info("Layout Contract disabled")
            return self._create_result(
                success=True,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error="Layout Contract disabled"
            )
        
        try:
            # Load image (already canonicalized from Phase 0)
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            # Step 1: Card Shape Check (already validated in Phase 0, but double-check)
            height, width = img.shape[:2]
            aspect_ratio = width / height
            geometry_valid = self._validate_geometry(aspect_ratio)
            
            # Step 2: Corner Detection (optional, for additional validation)
            corners_detected = self._detect_corners(img, processing_id)
            
            # Step 3: Photo Block Detection (critical for layout)
            photo_detected = self._detect_photo_block(img, processing_id)
            
            # Step 4: Define Layout Zones (based on photo detection)
            layout_zones = self._define_layout_zones(img, photo_detected, processing_id)
            
            result = self._create_result(
                success=True,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                geometry_valid=geometry_valid,
                aspect_ratio=aspect_ratio,
                corners_detected=corners_detected,
                photo_detected=photo_detected,
                layout_zones=layout_zones
            )
            
            logger.info(f"Layout Validation completed in {result['processing_time']:.3f}s")
            return result
            
        except Exception as e:
            logger.error(f"Layout Validation failed: {str(e)}")
            return self._create_result(
                success=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error=str(e)
            )
    
    def _validate_geometry(self, aspect_ratio: float) -> bool:
        """Validate ID card aspect ratio"""
        expected_ratio = self.ID1_ASPECT_RATIO
        tolerance = self.aspect_ratio_tolerance
        
        lower_bound = expected_ratio * (1 - tolerance)
        upper_bound = expected_ratio * (1 + tolerance)
        
        return lower_bound <= aspect_ratio <= upper_bound
    
    def _detect_corners(self, img: np.ndarray, processing_id: str) -> bool:
        """Detect card corners for additional validation"""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Apply threshold
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Find contours
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                return False
            
            # Find the largest contour (should be the card)
            largest_contour = max(contours, key=cv2.contourArea)
            
            # Approximate contour to polygon
            epsilon = 0.02 * cv2.arcLength(largest_contour, True)
            approx = cv2.approxPolyDP(largest_contour, epsilon, True)
            
            # Check if it has 4 corners (rectangle)
            has_corners = len(approx) == 4
            
            logger.info(f"Corner detection: {len(approx)} corners found")
            
            # Save corner detection result
            if self.dump_dir:
                corner_img = img.copy()
                cv2.drawContours(corner_img, [approx], -1, (0, 255, 0), 2)
                corner_path = self.dump_dir / f"phase1_corners_{processing_id}.png"
                cv2.imwrite(str(corner_path), corner_img)
            
            return has_corners
            
        except Exception as e:
            logger.debug(f"Corner detection failed: {str(e)}")
            return False
    
    def _detect_photo_block(self, img: np.ndarray, processing_id: str) -> bool:
        """Detect photo block on the left side"""
        height, width = img.shape[:2]
        
        # Assume photo is on left 1/3 of the card
        photo_region = img[:, :width//3]
        
        # Simple heuristic: detect face-like regions using skin color
        photo_mask = self._detect_face_regions(photo_region)
        
        if photo_mask is not None and np.sum(photo_mask) > 1000:
            # Photo detected
            logger.info("Photo block detected on left side")
            
            # Save photo detection result
            if self.dump_dir:
                photo_img = img.copy()
                # Highlight photo region
                photo_img[:height, :width//3][photo_mask > 0] = [0, 255, 0]  # Green highlight
                photo_path = self.dump_dir / f"phase1_photo_detected_{processing_id}.png"
                cv2.imwrite(str(photo_path), photo_img)
            
            return True
        else:
            # No photo detected
            logger.info("No photo block detected")
            return False
    
    def _detect_face_regions(self, img: np.ndarray) -> Optional[np.ndarray]:
        """Detect face-like regions using simple color heuristics"""
        try:
            # Convert to HSV for better skin color detection
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            
            # Skin color range (HSV)
            lower_skin = np.array([0, 20, 70], dtype=np.uint8)
            upper_skin = np.array([20, 255, 255], dtype=np.uint8)
            
            # Create mask for skin colors
            skin_mask = cv2.inRange(hsv, lower_skin, upper_skin)
            
            # Morphological operations to clean up
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_OPEN, kernel)
            skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_CLOSE, kernel)
            
            return skin_mask
            
        except Exception as e:
            logger.debug(f"Face detection failed: {str(e)}")
            return None
    
    def _define_layout_zones(self, img: np.ndarray, photo_detected: bool, processing_id: str) -> Dict[str, Any]:
        """Define layout zones based on photo detection"""
        height, width = img.shape[:2]
        
        zones = {
            "identity": {
                "name": "Primary Identity Zone",
                "region": "right_of_photo" if photo_detected else "right_half",
                "coordinates": {
                    "x": width//3 if photo_detected else width//2,
                    "y": 0,
                    "width": width - (width//3 if photo_detected else width//2),
                    "height": height
                }
            },
            "id_number": {
                "name": "ID Number Zone",
                "region": "center_upper",
                "coordinates": {
                    "x": 0,
                    "y": height // 6,
                    "width": width,
                    "height": height // 3
                }
            },
            "footer": {
                "name": "Footer / Authority Zone",
                "region": "bottom",
                "coordinates": {
                    "x": 0,
                    "y": height - height // 4,
                    "width": width,
                    "height": height // 4
                }
            }
        }
        
        # Save zone visualization
        if self.dump_dir:
            zone_img = img.copy()
            colors = {"identity": (255, 0, 0), "id_number": (0, 255, 0), "footer": (0, 0, 255)}
            
            for zone_name, zone_data in zones.items():
                coords = zone_data["coordinates"]
                cv2.rectangle(zone_img, 
                           (coords["x"], coords["y"]),
                           (coords["x"] + coords["width"], coords["y"] + coords["height"]),
                           colors[zone_name], 2)
            
            zone_path = self.dump_dir / f"phase1_zones_{processing_id}.png"
            cv2.imwrite(str(zone_path), zone_img)
        
        return zones
    
    def _create_result(self, success: bool, processing_time: float, processing_id: str, **kwargs) -> Dict[str, Any]:
        """Create result dictionary"""
        result = {
            "success": success,
            "processing_time": processing_time,
            "processing_id": processing_id,
            **kwargs
        }
        return result
