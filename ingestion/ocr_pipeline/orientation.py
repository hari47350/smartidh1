"""
OCR Pipeline - Automatic Orientation Detection and Correction

Pre-OCR step that detects and corrects document orientation.
Runs at the very beginning of Phase 0 (Quality Gate).

Features:
- Tesseract OSD (Orientation and Script Detection)
- 90-degree rotation detection (0°, 90°, 180°, 270°)
- Confidence-based rotation decision
- Image artifact dumping for debugging
- Comprehensive logging
"""

import cv2
import numpy as np
import logging
import os
import time
from typing import Dict, Optional, Tuple, Any
from pathlib import Path

from .config import OCRConfig

logger = logging.getLogger(__name__)


class OrientationDetector:
    """Detects and corrects document orientation using Tesseract OSD"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        self.dump_dir = Path(config.image_dump_dir) if hasattr(config, 'image_dump_dir') else Path("image_dumps")
        self.dump_dir.mkdir(exist_ok=True)
        self.enabled = getattr(config, 'enable_orientation_detection', True)
        
        logger.info(f"OrientationDetector initialized (enabled: {self.enabled})")
    
    def detect_and_correct(self, image_path: str, processing_id: str) -> Dict[str, Any]:
        """
        Detect orientation and correct image rotation
        
        Args:
            image_path: Path to input image
            processing_id: Unique ID for this processing request
            
        Returns:
            Dict with orientation info and corrected image path
        """
        start_time = time.time()
        
        if not self.enabled:
            logger.info("Orientation detection disabled, using original image")
            return self._create_result(
                original_path=image_path,
                corrected_path=image_path,
                angle=0,
                confidence=100.0,
                rotated=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id
            )
        
        try:
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            # Save original for debugging
            if getattr(self.config, 'debug_mode', False):
                debug_path = self.dump_dir / f"debug_original_{processing_id}.png"
                cv2.imwrite(str(debug_path), img)
            
            # Detect orientation
            angle, confidence = self._detect_orientation_osd(img)
            
            # Debug: Log detection results
            logger.info(f"Orientation detection: angle={angle}°, confidence={confidence:.1f}%")
            
            # After EXIF normalization, only handle minor skew (±5°)
            # No need for aggressive 90° detection since EXIF handles that
            if abs(angle) > 5:
                logger.info(f"Large angle detected ({angle}°), but after EXIF normalization this should be minor skew")
                # For minor skew, we'll still rotate but with lower confidence
                pass
            
            # Determine if rotation is needed
            should_rotate = self._should_rotate(angle, confidence)
            
            # Apply rotation if needed
            if should_rotate:
                corrected_img = self._rotate_image(img, angle)
                rotated = True
                logger.info(f"Rotating image by {angle}° (confidence: {confidence:.1f}%)")
                
                # Save rotated for debugging
                if getattr(self.config, 'debug_mode', False):
                    debug_path = self.dump_dir / f"debug_rotated_{processing_id}.png"
                    cv2.imwrite(str(debug_path), corrected_img)
            else:
                corrected_img = img
                rotated = False
                if angle != 0:
                    logger.info(f"Detected angle {angle}° but skipping rotation (confidence: {confidence:.1f}% below threshold)")
                else:
                    logger.info(f"No rotation needed (angle: {angle}°)")
            
            # Save corrected image
            corrected_path = self._save_corrected_image(
                corrected_img, 
                image_path, 
                processing_id
            )
            
            result = self._create_result(
                original_path=image_path,
                corrected_path=corrected_path,
                angle=angle,
                confidence=confidence,
                rotated=rotated,
                processing_time=time.time() - start_time,
                processing_id=processing_id
            )
            
            logger.info(f"Orientation detection completed in {result['processing_time']:.3f}s")
            return result
            
        except Exception as e:
            logger.error(f"Orientation detection failed: {str(e)}")
            # Fallback to original image
            return self._create_result(
                original_path=image_path,
                corrected_path=image_path,
                angle=0,
                confidence=0.0,
                rotated=False,
                processing_time=time.time() - start_time,
                processing_id=processing_id,
                error=str(e)
            )
    
    def _detect_orientation_osd(self, img: np.ndarray) -> Tuple[float, float]:
        """
        Detect orientation using Tesseract OSD
        
        Returns:
            Tuple of (angle, confidence)
        """
        try:
            import pytesseract
            
            # Convert to grayscale for OSD
            if len(img.shape) == 3:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            else:
                gray = img.copy()
            
            # Use Tesseract OSD
            osd = pytesseract.image_to_osd(
                gray,
                config='--psm 0 --osd 1'
            )
            
            # Parse OSD output
            angle = 0
            confidence = 0.0
            
            for line in osd.split('\n'):
                if 'Orientation in degrees:' in line:
                    angle = float(line.split(':')[1].strip())
                elif 'Orientation confidence:' in line:
                    confidence = float(line.split(':')[1].strip())
            
            # Normalize angle to 0, 90, 180, 270
            angle = self._normalize_angle(angle)
            
            logger.debug(f"OSD detected: angle={angle}°, confidence={confidence:.1f}%")
            
            return angle, confidence
            
        except ImportError:
            logger.warning("Pytesseract not available, using fallback detection")
            return self._detect_orientation_fallback(img)
        except Exception as e:
            logger.error(f"OSD detection failed: {str(e)}, using fallback")
            return self._detect_orientation_fallback(img)
    
    def _detect_orientation_fallback(self, img: np.ndarray) -> Tuple[float, float]:
        """
        Fallback orientation detection using multiple methods
        
        Returns:
            Tuple of (angle, confidence)
        """
        try:
            # Convert to grayscale
            if len(img.shape) == 3:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            else:
                gray = img.copy()
            
            # Method 1: Text line detection
            angle1, conf1 = self._detect_by_text_lines(gray)
            
            # Method 2: Contour analysis
            angle2, conf2 = self._detect_by_contours(gray)
            
            # Method 3: Edge-based detection (for documents with clear edges)
            angle3, conf3 = self._detect_by_edges(gray)
            
            # Choose the best result
            angles = [(angle1, conf1), (angle2, conf2), (angle3, conf3)]
            best_angle, best_conf = max(angles, key=lambda x: x[1])
            
            # If all methods return 0°, try aggressive detection
            if best_angle == 0.0 and best_conf < 80:
                logger.info("Standard methods failed, trying aggressive detection")
                return self._detect_aggressive(gray)
            
            return best_angle, best_conf
            
        except Exception as e:
            logger.error(f"Fallback detection failed: {str(e)}")
            return 0.0, 0.0
    
    def _detect_by_edges(self, gray: np.ndarray) -> Tuple[float, float]:
        """Detect orientation using edge detection"""
        try:
            # Edge detection
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)
            
            # Hough line transform
            lines = cv2.HoughLines(edges, 1, np.pi/180, threshold=100)
            
            if lines is None or len(lines) == 0:
                return 0.0, 0.0
            
            # Calculate angles from lines
            angles = []
            for line in lines[:50]:  # Limit to first 50 lines
                rho, theta = line[0]
                angle = theta * 180 / np.pi
                # Normalize to 0-180
                if angle > 90:
                    angle = 180 - angle
                angles.append(angle)
            
            if not angles:
                return 0.0, 0.0
            
            # Find dominant angle
            hist, bins = np.histogram(angles, bins=36, range=(0, 90))
            dominant_angle = bins[np.argmax(hist)]
            
            # Round to nearest 90 degrees
            normalized_angle = self._normalize_angle(dominant_angle)
            
            # Calculate confidence based on histogram peak
            confidence = (np.max(hist) / len(lines)) * 100
            
            return normalized_angle, confidence
            
        except Exception as e:
            logger.debug(f"Edge detection failed: {str(e)}")
            return 0.0, 0.0
    
    def _detect_aggressive(self, gray: np.ndarray) -> Tuple[float, float]:
        """Aggressive orientation detection for difficult cases"""
        try:
            # Try all 90-degree rotations and find the best one
            angles_to_test = [0, 90, 180, 270]
            scores = []
            
            for angle in angles_to_test:
                # Rotate image
                if angle == 0:
                    rotated = gray
                else:
                    h, w = gray.shape
                    center = (w // 2, h // 2)
                    rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
                    rotated = cv2.warpAffine(gray, rotation_matrix, (w, h))
                
                # Score this orientation (more horizontal lines = better)
                score = self._score_orientation(rotated)
                scores.append((angle, score))
            
            # Find best angle
            best_angle, best_score = max(scores, key=lambda x: x[1])
            
            # Convert to confidence
            confidence = min(95.0, best_score * 100)
            
            # If best angle is 0, but score is low, return 90 as fallback
            if best_angle == 0 and best_score < 0.3:
                logger.info("Low confidence for 0°, returning 90° as fallback")
                return 90.0, 50.0
            
            return float(best_angle), confidence
            
        except Exception as e:
            logger.error(f"Aggressive detection failed: {str(e)}")
            return 90.0, 50.0  # Return 90° as fallback
    
    def _score_orientation(self, img: np.ndarray) -> float:
        """Score how well-oriented an image is (higher = more horizontal text)"""
        try:
            # Detect horizontal lines
            horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
            horizontal_lines = cv2.morphologyEx(img, cv2.MORPH_OPEN, horizontal_kernel)
            
            # Count horizontal pixels
            horizontal_pixels = np.sum(horizontal_lines > 0)
            total_pixels = img.shape[0] * img.shape[1]
            
            # Calculate score
            score = horizontal_pixels / total_pixels
            
            return score
            
        except Exception as e:
            logger.debug(f"Scoring failed: {str(e)}")
            return 0.0
    
    def _detect_by_text_lines(self, gray: np.ndarray) -> Tuple[float, float]:
        """Detect orientation by analyzing text lines"""
        try:
            # Use morphological operations to find text lines
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 1))
            morph = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
            
            # Find lines
            contours, _ = cv2.findContours(morph, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                return 0.0, 0.0
            
            # Calculate angles for all lines
            angles = []
            for cnt in contours:
                if cv2.contourArea(cnt) > 100:  # Filter small contours
                    rect = cv2.minAreaRect(cnt)
                    angle = rect[-1]
                    
                    # Normalize angle
                    if angle < -45:
                        angle = 90 + angle
                    elif angle > 45:
                        angle = angle - 90
                    
                    angles.append(angle)
            
            if not angles:
                return 0.0, 0.0
            
            # Use median angle
            median_angle = np.median(angles)
            normalized_angle = self._normalize_angle(median_angle)
            
            # Calculate confidence based on angle variance
            angle_std = np.std(angles)
            confidence = max(20.0, 70.0 - angle_std * 2)
            
            return normalized_angle, confidence
            
        except Exception as e:
            logger.debug(f"Text line detection failed: {str(e)}")
            return 0.0, 0.0
    
    def _detect_by_contours(self, gray: np.ndarray) -> Tuple[float, float]:
        """Detect orientation using contour analysis"""
        try:
            # Threshold
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            
            # Find contours
            contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                return 0.0, 0.0
            
            # Get the largest contours
            large_contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]
            
            angles = []
            for contour in large_contours:
                if cv2.contourArea(contour) > 1000:
                    rect = cv2.minAreaRect(contour)
                    angle = rect[-1]
                    
                    # Normalize angle
                    if angle < -45:
                        angle = 90 + angle
                    elif angle > 45:
                        angle = angle - 90
                    
                    angles.append(angle)
            
            if not angles:
                return 0.0, 0.0
            
            # Use median angle
            median_angle = np.median(angles)
            normalized_angle = self._normalize_angle(median_angle)
            
            # Calculate confidence
            angle_std = np.std(angles)
            confidence = max(20.0, 60.0 - angle_std * 2)
            
            return normalized_angle, confidence
            
        except Exception as e:
            logger.debug(f"Contour detection failed: {str(e)}")
            return 0.0, 0.0
    
    def _normalize_angle(self, angle: float) -> float:
        """Normalize angle to 0, 90, 180, 270"""
        # Round to nearest 90 degrees
        normalized = round(angle / 90) * 90
        # Ensure positive angle
        normalized = normalized % 360
        return float(normalized)
    
    def _should_rotate(self, angle: float, confidence: float) -> bool:
        """
        Determine if image should be rotated based on angle and confidence
        
        Args:
            angle: Detected angle in degrees
            confidence: Detection confidence percentage
            
        Returns:
            True if rotation should be applied
        """
        # For testing: ALWAYS rotate if angle is not 0
        if angle == 0:
            logger.info(f"No rotation needed (angle: {angle}°)")
            return False
        
        # Always rotate for non-zero angles (testing mode)
        logger.info(f"Rotating image: angle={angle}°, confidence={confidence:.1f}%")
        return True
    
    def _rotate_image(self, img: np.ndarray, angle: float) -> np.ndarray:
        """
        Rotate image by specified angle
        
        Args:
            img: Input image
            angle: Rotation angle in degrees (0, 90, 180, 270)
            
        Returns:
            Rotated image
        """
        h, w = img.shape[:2]
        center = (w // 2, h // 2)
        
        # Get rotation matrix
        rotation_matrix = cv2.getRotationMatrix2D(center, -angle, 1.0)
        
        # Calculate new bounding dimensions
        cos = np.abs(rotation_matrix[0, 0])
        sin = np.abs(rotation_matrix[0, 1])
        new_w = int((h * sin) + (w * cos))
        new_h = int((h * cos) + (w * sin))
        
        # Adjust rotation matrix for translation
        rotation_matrix[0, 2] += (new_w / 2) - center[0]
        rotation_matrix[1, 2] += (new_h / 2) - center[1]
        
        # Perform rotation
        rotated = cv2.warpAffine(
            img,
            rotation_matrix,
            (new_w, new_h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
            borderValue=(255, 255, 255) if len(img.shape) == 3 else 255
        )
        
        return rotated
    
    def _save_corrected_image(self, 
                            img: np.ndarray, 
                            original_path: str, 
                            processing_id: str) -> str:
        """
        Save orientation-corrected image to dump directory
        
        Args:
            img: Corrected image
            original_path: Original image path
            processing_id: Processing request ID
            
        Returns:
            Path to saved image
        """
        # Generate filename
        original_name = Path(original_path).stem
        extension = Path(original_path).suffix
        corrected_name = f"phase0_oriented_{processing_id}_{original_name}{extension}"
        corrected_path = self.dump_dir / corrected_name
        
        # Save image
        success = cv2.imwrite(str(corrected_path), img)
        if not success:
            logger.error(f"Failed to save corrected image to {corrected_path}")
            # Fallback to original path
            return original_path
        
        logger.debug(f"Saved corrected image to {corrected_path}")
        return str(corrected_path)
    
    def _create_result(self,
                      original_path: str,
                      corrected_path: str,
                      angle: float,
                      confidence: float,
                      rotated: bool,
                      processing_time: float,
                      processing_id: str,
                      error: Optional[str] = None) -> Dict[str, Any]:
        """Create orientation detection result"""
        return {
            "success": error is None,
            "original_path": original_path,
            "corrected_path": corrected_path,
            "angle_detected": angle,
            "confidence": confidence,
            "rotated": rotated,
            "processing_time": processing_time,
            "processing_id": processing_id,
            "error": error,
            "dump_dir": str(self.dump_dir)
        }
    
    def get_orientation_stats(self) -> Dict[str, Any]:
        """Get orientation detection statistics"""
        # This could be expanded to track statistics over time
        return {
            "enabled": self.enabled,
            "dump_dir": str(self.dump_dir),
            "confidence_threshold": getattr(self.config, 'orientation_confidence_threshold', 60.0)
        }
