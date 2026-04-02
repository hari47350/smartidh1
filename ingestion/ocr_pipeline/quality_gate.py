"""
OCR Pipeline - Phase 0: Input Quality Gate

Assesses document quality before OCR processing to:
1. Reject unsuitable images early
2. Recommend appropriate processing strategies
3. Provide quality metrics for monitoring
"""

import cv2
import numpy as np
from PIL import Image
import os
import logging
from typing import Dict, Tuple, Optional, List
from pathlib import Path

from .config import OCRConfig

logger = logging.getLogger(__name__)


class QualityGate:
    """Assesses input document quality before OCR processing"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        self.min_dpi = config.min_dpi
        self.blur_threshold = config.blur_threshold
        self.max_file_size = config.max_file_size_mb * 1024 * 1024  # Convert to bytes
        
    def assess(self, image_path: str) -> Dict:
        """
        Perform comprehensive quality assessment
        
        Returns:
            Dict containing:
            - passed: bool - Whether image meets minimum quality
            - checks: dict - Individual check results
            - recommendations: list - Improvement suggestions
            - quality_score: float - Overall quality score (0-100)
        """
        results = {
            "passed": True,
            "checks": {},
            "recommendations": [],
            "quality_score": 0
        }
        
        try:
            # Check file size first
            file_size = os.path.getsize(image_path)
            if file_size > self.max_file_size:
                results["passed"] = False
                results["checks"]["file_size"] = {
                    "value": file_size / (1024 * 1024),  # MB
                    "status": "failed",
                    "message": f"File too large: {file_size / (1024 * 1024):.1f}MB"
                }
                results["recommendations"].append(
                    f"Compress image to under {self.config.max_file_size_mb}MB"
                )
                return results
            else:
                results["checks"]["file_size"] = {
                    "value": file_size / (1024 * 1024),
                    "status": "passed"
                }
            
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                results["passed"] = False
                results["checks"]["load_error"] = {
                    "status": "failed",
                    "message": "Could not load image"
                }
                results["recommendations"].append("Check image format and integrity")
                return results
            
            # Perform quality checks
            checks = []
            
            # 1. Resolution check
            dpi_result = self._check_resolution(img)
            results["checks"]["resolution"] = dpi_result
            checks.append(dpi_result["score"])
            
            # 2. Blur detection
            blur_result = self._check_blur(img)
            results["checks"]["blur"] = blur_result
            checks.append(blur_result["score"])
            
            # 3. Noise assessment
            noise_result = self._check_noise(img)
            results["checks"]["noise"] = noise_result
            checks.append(noise_result["score"])
            
            # 4. Contrast assessment
            contrast_result = self._check_contrast(img)
            results["checks"]["contrast"] = contrast_result
            checks.append(contrast_result["score"])
            
            # 5. Orientation detection
            orientation_result = self._check_orientation(img)
            results["checks"]["orientation"] = orientation_result
            checks.append(orientation_result["score"])
            
            # 6. Aspect ratio check
            aspect_result = self._check_aspect_ratio(img)
            results["checks"]["aspect_ratio"] = aspect_result
            checks.append(aspect_result["score"])
            
            # Calculate overall quality score
            results["quality_score"] = np.mean(checks)
            
            # Determine if passed based on critical failures
            critical_failures = []
            
            if dpi_result["status"] == "failed":
                critical_failures.append("Low resolution")
                results["recommendations"].append(
                    f"Rescan at higher resolution (minimum {self.min_dpi} DPI)"
                )
            
            if blur_result["status"] == "failed":
                critical_failures.append("Excessive blur")
                results["recommendations"].append(
                    "Ensure image is sharp and in focus"
                )
            
            if contrast_result["status"] == "failed":
                results["recommendations"].append(
                    "Improve lighting or use image enhancement"
                )
            
            # If any critical failures, mark as failed
            if critical_failures:
                results["passed"] = False
                logger.warning(f"Quality check failed: {', '.join(critical_failures)}")
            
            # Add recommendations for non-critical issues
            if noise_result["status"] == "warning":
                results["recommendations"].append(
                    "Consider noise reduction preprocessing"
                )
            
            if orientation_result["status"] == "warning":
                results["recommendations"].append(
                    f"Image may need rotation ({orientation_result['angle']}°)"
                )
            
        except Exception as e:
            logger.error(f"Error in quality assessment: {str(e)}")
            results["passed"] = False
            results["checks"]["error"] = {
                "status": "failed",
                "message": str(e)
            }
            results["recommendations"].append("Internal error during quality check")
        
        return results
    
    def _check_resolution(self, img: np.ndarray) -> Dict:
        """Check image resolution/DPI"""
        h, w = img.shape[:2]
        
        # Estimate DPI (assuming standard paper sizes if no metadata)
        # Common document sizes in mm
        common_sizes = [
            (210, 297),  # A4
            (216, 279),  # US Letter
            (105, 148),  # A6
            (74, 105),   # A7
        ]
        
        best_dpi = 0
        for doc_w, doc_h in common_sizes:
            # Calculate DPI for both orientations
            dpi_w = w * 25.4 / doc_w
            dpi_h = h * 25.4 / doc_h
            avg_dpi = (dpi_w + dpi_h) / 2
            best_dpi = max(best_dpi, avg_dpi)
        
        # Fallback estimation if no standard size matches
        if best_dpi < 50:
            best_dpi = min(w, h) * 25.4 / 100  # Assume 100mm minimum dimension
        
        status = "passed" if best_dpi >= self.min_dpi else "failed"
        score = min(100, (best_dpi / self.min_dpi) * 100)
        
        return {
            "status": status,
            "score": score,
            "value": round(best_dpi, 1),
            "message": f"Estimated DPI: {best_dpi:.1f}"
        }
    
    def _check_blur(self, img: np.ndarray) -> Dict:
        """Detect image blur using Laplacian variance"""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        
        # Normalize score (typical values: clear > 100, blurry < 100)
        score = min(100, (laplacian_var / self.blur_threshold) * 100)
        status = "passed" if laplacian_var >= self.blur_threshold else "failed"
        
        return {
            "status": status,
            "score": score,
            "value": round(laplacian_var, 2),
            "message": f"Blur score: {laplacian_var:.2f}"
        }
    
    def _check_noise(self, img: np.ndarray) -> Dict:
        """Assess image noise levels"""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Simple noise estimation using high-frequency content
        kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
        sharpened = cv2.filter2D(gray, -1, kernel)
        noise = np.std(sharpened - gray)
        
        # Normalize score (lower noise is better)
        # Typical range: 5-50 for good images
        if noise < 10:
            score = 100
            status = "passed"
        elif noise < 30:
            score = 100 - ((noise - 10) * 2)
            status = "passed"
        else:
            score = max(0, 60 - (noise - 30))
            status = "warning" if score > 40 else "failed"
        
        return {
            "status": status,
            "score": score,
            "value": round(noise, 2),
            "message": f"Noise level: {noise:.2f}"
        }
    
    def _check_contrast(self, img: np.ndarray) -> Dict:
        """Check image contrast using standard deviation"""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        contrast = gray.std()
        
        # Normalize score (higher contrast is better)
        # Typical range: 30-80 for good images
        if contrast > 60:
            score = 100
            status = "passed"
        elif contrast > 40:
            score = 50 + ((contrast - 40) * 2.5)
            status = "passed"
        else:
            score = max(0, contrast * 1.25)
            status = "failed" if score < 30 else "warning"
        
        return {
            "status": status,
            "score": score,
            "value": round(contrast, 2),
            "message": f"Contrast: {contrast:.2f}"
        }
    
    def _check_orientation(self, img: np.ndarray) -> Dict:
        """Detect if image needs rotation"""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Try to detect text lines
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLines(edges, 1, np.pi/180, 100)
        
        if lines is None:
            return {
                "status": "passed",
                "score": 100,
                "angle": 0,
                "message": "No clear orientation detected"
            }
        
        angles = []
        for rho, theta in lines[:, 0]:
            angle = theta * 180 / np.pi
            # Normalize to 0-180 range
            if angle > 90:
                angle = 180 - angle
            angles.append(angle)
        
        if angles:
            median_angle = np.median(angles)
            deviation = abs(median_angle)
            
            # Score based on how close to 0° (correct orientation)
            score = max(0, 100 - (deviation * 2))
            
            status = "passed" if deviation < 5 else "warning"
            
            return {
                "status": status,
                "score": score,
                "angle": round(median_angle, 1),
                "message": f"Orientation: {median_angle:.1f}°"
            }
        
        return {
            "status": "passed",
            "score": 100,
            "angle": 0,
            "message": "Orientation not determined"
        }
    
    def _check_aspect_ratio(self, img: np.ndarray) -> Dict:
        """Check if aspect ratio is typical for documents"""
        h, w = img.shape[:2]
        ratio = w / h
        
        # Common document aspect ratios
        common_ratios = [
            (1.414, 0.1),  # A4 portrait
            (0.707, 0.1),  # A4 landscape
            (1.294, 0.1),  # US Letter portrait
            (0.773, 0.1),  # US Letter landscape
        ]
        
        # Find closest match
        min_diff = float('inf')
        for target_ratio, tolerance in common_ratios:
            diff = abs(ratio - target_ratio)
            if diff < min_diff:
                min_diff = diff
        
        # Score based on how close to common ratio
        if min_diff < 0.1:
            score = 100
            status = "passed"
        elif min_diff < 0.2:
            score = 100 - ((min_diff - 0.1) * 500)
            status = "passed"
        else:
            score = max(0, 50 - ((min_diff - 0.2) * 250))
            status = "warning"
        
        return {
            "status": status,
            "score": score,
            "value": round(ratio, 2),
            "message": f"Aspect ratio: {ratio:.2f}"
        }
    
    def get_preprocessing_recommendations(self, quality_result: Dict) -> List[str]:
        """Get specific preprocessing recommendations based on quality issues"""
        recommendations = []
        
        if quality_result["checks"].get("blur", {}).get("status") == "failed":
            recommendations.append("Apply sharpening filter")
        
        if quality_result["checks"].get("noise", {}).get("status") in ["warning", "failed"]:
            recommendations.append("Apply noise reduction")
        
        if quality_result["checks"].get("contrast", {}).get("status") in ["warning", "failed"]:
            recommendations.append("Apply contrast enhancement")
        
        if quality_result["checks"].get("orientation", {}).get("status") == "warning":
            angle = quality_result["checks"]["orientation"]["angle"]
            recommendations.append(f"Rotate image by {-angle}°")
        
        return recommendations
