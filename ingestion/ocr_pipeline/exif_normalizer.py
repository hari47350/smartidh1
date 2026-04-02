"""
EXIF Orientation Normalization Module

Normalizes EXIF orientation metadata for all images before any OCR processing.
This ensures consistent orientation detection and OCR results.
"""

import logging
import os
from pathlib import Path
from typing import Tuple, Dict, Any, Optional
import time

try:
    from PIL import Image, ImageOps
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logging.warning("PIL/Pillow not available, EXIF normalization disabled")

logger = logging.getLogger(__name__)


class EXIFNormalizer:
    """
    Normalizes EXIF orientation metadata for images
    """
    
    # EXIF orientation values and their meanings
    EXIF_ORIENTATION_MAP = {
        1: "Normal (0°)",
        2: "Flip horizontal",
        3: "Rotate 180°",
        4: "Flip vertical",
        5: "Transpose (flip horizontal + rotate 90° CW)",
        6: "Rotate 90° CW",
        7: "Transverse (flip horizontal + rotate 270° CW)",
        8: "Rotate 270° CW"
    }
    
    def __init__(self, dump_dir: str = "./image_dumps/"):
        self.dump_dir = Path(dump_dir)
        self.dump_dir.mkdir(exist_ok=True)
        self.enabled = PIL_AVAILABLE
    
    def normalize_exif(self, image_path: str, processing_id: str) -> Dict[str, Any]:
        """
        Normalize EXIF orientation for an image
        
        Args:
            image_path: Path to input image
            processing_id: Unique ID for this processing request
            
        Returns:
            Dict with normalization info and normalized image path
        """
        start_time = time.time()
        
        if not self.enabled:
            logger.info("EXIF normalization disabled (PIL not available)")
            return self._create_result(
                original_path=image_path,
                normalized_path=image_path,
                exif_orientation=None,
                rotation_applied=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error="PIL not available"
            )
        
        try:
            # Load image with PIL
            with Image.open(image_path) as img:
                # Get original EXIF orientation
                exif = img._getexif()
                original_orientation = None
                
                if exif is not None:
                    # Get orientation tag (0x0112)
                    from PIL.ExifTags import TAGS
                    orientation_tag = 0x0112
                    
                    for tag_id, value in exif.items():
                        if tag_id == orientation_tag:
                            original_orientation = value
                            break
                
                # Save raw version for debugging
                raw_path = self.dump_dir / f"phase0_raw_{processing_id}{Path(image_path).suffix}"
                img.save(raw_path)
                
                # Check if normalization is needed
                needs_normalization = (
                    original_orientation is not None and 
                    original_orientation != 1 and 
                    original_orientation in self.EXIF_ORIENTATION_MAP
                )
                
                if needs_normalization:
                    logger.info(f"Normalizing EXIF orientation: {original_orientation} ({self.EXIF_ORIENTATION_MAP.get(original_orientation, 'Unknown')})")
                    
                    # Apply EXIF transformation
                    normalized_img = ImageOps.exif_transpose(img)
                    
                    # Remove EXIF orientation tag to prevent double-rotation
                    if hasattr(normalized_img, '_getexif'):
                        normalized_exif = normalized_img._getexif()
                        if normalized_exif is not None:
                            normalized_exif.pop(0x0112, None)
                    
                    rotation_applied = True
                    logger.info(f"EXIF normalization applied for orientation {original_orientation}")
                else:
                    # No normalization needed
                    normalized_img = img
                    rotation_applied = False
                    
                    if original_orientation is None:
                        logger.info("No EXIF orientation data found")
                    elif original_orientation == 1:
                        logger.info("EXIF orientation already normal (1)")
                    else:
                        logger.warning(f"Unknown EXIF orientation: {original_orientation}")
                
                # Save normalized version
                normalized_path = self.dump_dir / f"phase0_exif_normalized_{processing_id}{Path(image_path).suffix}"
                normalized_img.save(normalized_path)
                
                result = self._create_result(
                    original_path=image_path,
                    normalized_path=str(normalized_path),
                    exif_orientation=original_orientation,
                    rotation_applied=rotation_applied,
                    processing_time=time.time() - start_time,
                    processing_id=processing_id
                )
                
                logger.info(f"EXIF normalization completed in {result['processing_time']:.3f}s")
                return result
                
        except Exception as e:
            logger.error(f"EXIF normalization failed: {str(e)}")
            # Fallback to original image
            return self._create_result(
                original_path=image_path,
                normalized_path=image_path,
                exif_orientation=None,
                rotation_applied=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error=str(e)
            )
    
    def _create_result(self, original_path: str, normalized_path: str, exif_orientation: Optional[int], 
                      rotation_applied: bool, processing_time: float, processing_id: str, 
                      error: str = None) -> Dict[str, Any]:
        """Create result dictionary"""
        return {
            "success": error is None,
            "original_path": original_path,
            "normalized_path": normalized_path,
            "exif_orientation_detected": exif_orientation is not None,
            "exif_orientation_value": exif_orientation,
            "exif_rotation_applied": rotation_applied,
            "exif_orientation_description": self.EXIF_ORIENTATION_MAP.get(exif_orientation, None) if exif_orientation else None,
            "processing_time": processing_time,
            "processing_id": processing_id,
            "error": error
        }
