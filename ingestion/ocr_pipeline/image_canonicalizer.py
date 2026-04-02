"""
Image Canonicalization Module

Phase 0: Normalizes images to a canonical state before any processing.
Combines EXIF normalization, aspect ratio validation, and orientation normalization.
"""

import logging
import os
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
import time

try:
    from PIL import Image, ImageOps
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logging.warning("PIL/Pillow not available, some canonicalization features disabled")

from .exif_normalizer import EXIFNormalizer
from .orientation import OrientationDetector

logger = logging.getLogger(__name__)


class ImageCanonicalizer:
    """
    Phase 0: Image Canonicalization
    
    Normalizes images to a standard state:
    1. EXIF normalization
    2. Aspect ratio validation
    3. Orientation normalization
    """
    
    # Standard ID-1 card dimensions (ISO/IEC 7810)
    ID1_ASPECT_RATIO = 1.586  # 85.6mm × 53.98mm
    ASPECT_RATIO_TOLERANCE = 0.05  # ±5%
    
    def __init__(self, config: Dict[str, Any], dump_dir: str = "./image_dumps/"):
        self.config = config
        self.dump_dir = Path(dump_dir)
        self.dump_dir.mkdir(exist_ok=True)
        
        # Initialize sub-modules
        self.exif_normalizer = EXIFNormalizer(dump_dir=dump_dir)
        self.orientation_detector = OrientationDetector(config)
        
        self.enabled = config.get("enabled", True)
        self.validate_aspect_ratio = config.get("validate_aspect_ratio", True)
        self.normalize_orientation = config.get("normalize_orientation", True)
        
        logger.info(f"Image Canonicalizer initialized: enabled={self.enabled}")
    
    def canonicalize(self, image_path: str, processing_id: str) -> Dict[str, Any]:
        """
        Canonicalize an image to standard state
        
        Args:
            image_path: Path to input image
            processing_id: Unique ID for this processing request
            
        Returns:
            Dict with canonicalization results
        """
        start_time = time.time()
        
        if not self.enabled:
            logger.info("Image Canonicalizer disabled")
            return self._create_result(
                success=True,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                canonical_path=image_path,
                error="Canonicalizer disabled"
            )
        
        try:
            # Step 1: EXIF Normalization
            logger.info("Step 1: EXIF Normalization")
            exif_result = self.exif_normalizer.normalize_exif(image_path, processing_id)
            if not exif_result["success"]:
                logger.error(f"EXIF normalization failed: {exif_result.get('error')}")
                return self._create_result(
                    success=False,
                    processing_time=time.time() - start_time,
                    processing_id=processing_id,
                    error=f"EXIF normalization failed: {exif_result.get('error')}"
                )
            
            # Use EXIF-normalized image
            current_path = exif_result["normalized_path"]
            img = cv2.imread(current_path)
            if img is None:
                raise ValueError(f"Could not load image: {current_path}")
            
            # Step 2: Aspect Ratio Validation
            aspect_ratio_valid = True
            aspect_ratio = 0.0
            if self.validate_aspect_ratio:
                logger.info("Step 2: Aspect Ratio Validation")
                height, width = img.shape[:2]
                aspect_ratio = width / height
                
                expected_ratio = self.ID1_ASPECT_RATIO
                tolerance = self.ASPECT_RATIO_TOLERANCE
                
                lower_bound = expected_ratio * (1 - tolerance)
                upper_bound = expected_ratio * (1 + tolerance)
                
                aspect_ratio_valid = lower_bound <= aspect_ratio <= upper_bound
                
                if not aspect_ratio_valid:
                    logger.warning(f"Invalid aspect ratio: {aspect_ratio:.3f} (expected: {expected_ratio:.3f} ± {tolerance*100}%)")
                else:
                    logger.info(f"Aspect ratio valid: {aspect_ratio:.3f}")
            
            # Step 3: Orientation Normalization
            orientation_applied = False
            if self.normalize_orientation:
                logger.info("Step 3: Orientation Normalization")
                height, width = img.shape[:2]
                
                # Ensure long edge is horizontal (ID card orientation)
                if height > width:
                    logger.info("Rotating image 90° to make long edge horizontal")
                    img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
                    orientation_applied = True
                
                # Also handle minor skew correction
                orientation_result = self.orientation_detector.detect_and_correct(current_path, processing_id)
                if orientation_result and orientation_result.get("rotated"):
                    logger.info(f"Minor skew correction: {orientation_result['angle_detected']}°")
                    img = cv2.imread(orientation_result["corrected_path"])
                    orientation_applied = True
            
            # Save canonical image
            canonical_path = self.dump_dir / f"phase0_canonical_{processing_id}{Path(image_path).suffix}"
            cv2.imwrite(str(canonical_path), img)
            
            result = self._create_result(
                success=True,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                canonical_path=str(canonical_path),
                exif_result=exif_result,
                aspect_ratio=aspect_ratio,
                aspect_ratio_valid=aspect_ratio_valid,
                orientation_applied=orientation_applied
            )
            
            logger.info(f"Image Canonicalization completed in {result['processing_time']:.3f}s")
            return result
            
        except Exception as e:
            logger.error(f"Image Canonicalization failed: {str(e)}")
            return self._create_result(
                success=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error=str(e)
            )
    
    def _create_result(self, success: bool, processing_time: float, processing_id: str, **kwargs) -> Dict[str, Any]:
        """Create result dictionary"""
        result = {
            "success": success,
            "processing_time": processing_time,
            "processing_id": processing_id,
            **kwargs
        }
        return result
