"""
OCR Pipeline - Phase 3: Aggressive Preprocessing

Advanced image preprocessing techniques for difficult images:
- Adaptive thresholding
- Morphological operations
- Noise removal
- Deskewing
- Background removal
- Contrast enhancement
"""

import cv2
import numpy as np
import logging
import time
from typing import Dict, List, Optional, Tuple, Any
from PIL import Image, ImageEnhance, ImageFilter

from .config import OCRConfig

logger = logging.getLogger(__name__)


class AggressivePreprocessor:
    """Advanced preprocessing for difficult images"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        self.methods = config.phase_3_methods
        logger.info(f"AggressivePreprocessor initialized with methods: {self.methods}")
    
    def preprocess(self, image_path: str) -> Dict[str, Any]:
        """
        Apply aggressive preprocessing to improve OCR quality
        
        Returns:
            Dict with preprocessed image path and metadata
        """
        start_time = time.time()
        
        try:
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            original_shape = img.shape
            
            # Track which methods were applied
            applied_methods = []
            quality_improvements = {}
            
            # Apply preprocessing methods in order
            processed = img.copy()
            
            # 1. Deskew first
            if "deskew" in self.methods or True:  # Always try deskew
                processed, angle = self._deskew(processed)
                if abs(angle) > 0.5:
                    applied_methods.append(f"deskew ({angle:.1f}°)")
                    quality_improvements["deskew"] = abs(angle)
            
            # 2. Convert to grayscale for further processing
            if len(processed.shape) == 3:
                gray = cv2.cvtColor(processed, cv2.COLOR_BGR2GRAY)
            else:
                gray = processed
            
            # 3. Noise removal
            if "noise_removal" in self.methods:
                gray = self._remove_noise(gray)
                applied_methods.append("noise_removal")
            
            # 4. Contrast enhancement
            if "contrast_enhancement" in self.methods:
                gray, contrast_gain = self._enhance_contrast(gray)
                applied_methods.append(f"contrast_enhancement ({contrast_gain:.1f}x)")
                quality_improvements["contrast"] = contrast_gain
            
            # 5. Adaptive thresholding
            if "adaptive_threshold" in self.methods:
                gray = self._adaptive_threshold(gray)
                applied_methods.append("adaptive_threshold")
            
            # 6. Morphological operations
            if "morphological_operations" in self.methods:
                gray = self._morphological_cleanup(gray)
                applied_methods.append("morphological_operations")
            
            # 7. Background removal
            if "background_removal" in self.methods:
                gray = self._remove_background(gray)
                applied_methods.append("background_removal")
            
            # 8. Sharpening
            if "sharpen" in self.methods:
                gray = self._sharpen(gray)
                applied_methods.append("sharpen")
            
            # 9. Border removal
            if "border_removal" in self.methods:
                gray = self._remove_borders(gray)
                applied_methods.append("border_removal")
            
            # Calculate quality improvement
            quality_score = self._calculate_quality_score(gray)
            
            result = {
                "success": True,
                "processed_image": gray,
                "original_shape": original_shape,
                "processed_shape": gray.shape,
                "applied_methods": applied_methods,
                "quality_improvements": quality_improvements,
                "quality_score": quality_score,
                "processing_time": time.time() - start_time
            }
            
            logger.info(f"Preprocessing completed: {len(applied_methods)} methods applied in {result['processing_time']:.2f}s")
            
            return result
            
        except Exception as e:
            logger.error(f"Preprocessing failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "processing_time": time.time() - start_time
            }
    
    def _deskew(self, img: np.ndarray) -> Tuple[np.ndarray, float]:
        """Detect and correct skew angle"""
        # Convert to grayscale if needed
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()
        
        # Detect edges
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        
        # Detect lines using Hough transform
        lines = cv2.HoughLines(edges, 1, np.pi/180, 100)
        
        if lines is None:
            return img, 0.0
        
        # Calculate angles
        angles = []
        for rho, theta in lines[:, 0]:
            angle = (theta * 180 / np.pi) - 90
            if -45 < angle < 45:  # Filter reasonable angles
                angles.append(angle)
        
        if not angles:
            return img, 0.0
        
        # Get median angle
        median_angle = np.median(angles)
        
        # Only correct if angle is significant
        if abs(median_angle) > 0.5:
            # Rotate image
            h, w = img.shape[:2]
            center = (w // 2, h // 2)
            rotation_matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
            rotated = cv2.warpAffine(
                img, 
                rotation_matrix, 
                (w, h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE
            )
            return rotated, median_angle
        
        return img, 0.0
    
    def _remove_noise(self, gray: np.ndarray) -> np.ndarray:
        """Remove noise using multiple techniques"""
        # Non-local means denoising
        denoised = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7, searchWindowSize=21)
        
        # Median blur for salt-and-pepper noise
        denoised = cv2.medianBlur(denoised, 3)
        
        return denoised
    
    def _enhance_contrast(self, gray: np.ndarray) -> Tuple[np.ndarray, float]:
        """Enhance image contrast"""
        # Calculate original contrast
        original_std = gray.std()
        
        # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # Calculate contrast gain
        enhanced_std = enhanced.std()
        gain = enhanced_std / original_std if original_std > 0 else 1.0
        
        return enhanced, gain
    
    def _adaptive_threshold(self, gray: np.ndarray) -> np.ndarray:
        """Apply adaptive thresholding"""
        # Gaussian adaptive threshold
        binary = cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            blockSize=11,
            C=2
        )
        
        return binary
    
    def _morphological_cleanup(self, gray: np.ndarray) -> np.ndarray:
        """Apply morphological operations to clean up image"""
        # Create kernel
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        
        # Opening to remove small noise
        opened = cv2.morphologyEx(gray, cv2.MORPH_OPEN, kernel)
        
        # Closing to fill small holes
        closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)
        
        return closed
    
    def _remove_background(self, gray: np.ndarray) -> np.ndarray:
        """Remove background using morphological operations"""
        # Create large kernel for background estimation
        kernel_size = max(gray.shape) // 20
        if kernel_size % 2 == 0:
            kernel_size += 1
        
        # Estimate background using morphological opening with large kernel
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        background = cv2.morphologyEx(gray, cv2.MORPH_OPEN, kernel)
        
        # Subtract background
        foreground = cv2.subtract(gray, background)
        
        # Normalize
        foreground = cv2.normalize(foreground, None, 0, 255, cv2.NORM_MINMAX)
        
        return foreground.astype(np.uint8)
    
    def _sharpen(self, gray: np.ndarray) -> np.ndarray:
        """Apply sharpening filter"""
        # Unsharp masking
        blurred = cv2.GaussianBlur(gray, (0, 0), 3)
        sharpened = cv2.addWeighted(gray, 1.5, blurred, -0.5, 0)
        
        return sharpened
    
    def _remove_borders(self, gray: np.ndarray) -> np.ndarray:
        """Remove black borders from image"""
        # Find non-zero region
        coords = cv2.findNonZero(gray)
        if coords is None:
            return gray
        
        x, y, w, h = cv2.boundingRect(coords)
        
        # Add small padding
        padding = 5
        x = max(0, x - padding)
        y = max(0, y - padding)
        w = min(gray.shape[1] - x, w + 2 * padding)
        h = min(gray.shape[0] - y, h + 2 * padding)
        
        return gray[y:y+h, x:x+w]
    
    def _calculate_quality_score(self, img: np.ndarray) -> float:
        """Calculate quality score for preprocessed image"""
        scores = []
        
        # Contrast score
        contrast = img.std()
        contrast_score = min(100, (contrast / 50) * 100)
        scores.append(contrast_score)
        
        # Sharpness score (Laplacian variance)
        laplacian_var = cv2.Laplacian(img, cv2.CV_64F).var()
        sharpness_score = min(100, (laplacian_var / 100) * 100)
        scores.append(sharpness_score)
        
        # Noise score (lower is better)
        noise = self._estimate_noise(img)
        noise_score = max(0, 100 - (noise * 5))
        scores.append(noise_score)
        
        return np.mean(scores)
    
    def _estimate_noise(self, img: np.ndarray) -> float:
        """Estimate image noise level"""
        # Use high-pass filter to estimate noise
        kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
        filtered = cv2.filter2D(img.astype(np.float32), -1, kernel)
        noise = np.std(filtered - img)
        return noise
    
    def get_best_preprocessing_pipeline(self, image_path: str) -> List[str]:
        """Analyze image and recommend best preprocessing methods"""
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return self.methods
        
        recommended = []
        
        # Check if deskewing needed
        edges = cv2.Canny(img, 50, 150)
        lines = cv2.HoughLines(edges, 1, np.pi/180, 100)
        if lines is not None:
            angles = [(theta * 180 / np.pi) - 90 for _, theta in lines[:, 0]]
            if any(abs(a) > 2 for a in angles if -45 < a < 45):
                recommended.append("deskew")
        
        # Check contrast
        if img.std() < 40:
            recommended.append("contrast_enhancement")
        
        # Check noise level
        noise = self._estimate_noise(img)
        if noise > 15:
            recommended.append("noise_removal")
        
        # Check sharpness
        sharpness = cv2.Laplacian(img, cv2.CV_64F).var()
        if sharpness < 50:
            recommended.append("sharpen")
        
        # Always consider adaptive threshold for documents
        recommended.append("adaptive_threshold")
        
        # Morphological cleanup is generally helpful
        recommended.append("morphological_operations")
        
        return recommended


class PreprocessingPipeline:
    """Configurable preprocessing pipeline"""
    
    def __init__(self, config: OCRConfig):
        self.config = config
        self.preprocessor = AggressivePreprocessor(config)
    
    def process(self, image_path: str, auto_select: bool = True) -> Dict[str, Any]:
        """
        Process image with preprocessing pipeline
        
        Args:
            image_path: Path to input image
            auto_select: Automatically select best preprocessing methods
        """
        if auto_select:
            # Get recommended methods
            recommended = self.preprocessor.get_best_preprocessing_pipeline(image_path)
            self.preprocessor.methods = recommended
            logger.info(f"Auto-selected preprocessing methods: {recommended}")
        
        return self.preprocessor.preprocess(image_path)
    
    def process_with_ocr(self, image_path: str, document_type: Optional[str] = None) -> Dict[str, Any]:
        """
        Apply preprocessing and then OCR
        """
        import pytesseract
        
        # Preprocess
        prep_result = self.process(image_path, auto_select=True)
        
        if not prep_result["success"]:
            return {
                "success": False,
                "error": prep_result.get("error"),
                "preprocessing_time": prep_result.get("processing_time", 0)
            }
        
        # OCR on preprocessed image
        processed_img = prep_result["processed_image"]
        
        # Get OCR data
        start_time = time.time()
        data = pytesseract.image_to_data(
            processed_img,
            config='--psm 6 --oem 3',
            output_type=pytesseract.Output.DICT
        )
        
        # Extract text and confidence
        text = pytesseract.image_to_string(processed_img, config='--psm 6 --oem 3')
        
        # Calculate confidence
        confidences = [int(c) for c in data['conf'] if int(c) > 0]
        confidence = np.mean(confidences) if confidences else 0
        
        return {
            "success": True,
            "text": text,
            "confidence": confidence,
            "preprocessing": {
                "methods": prep_result["applied_methods"],
                "quality_score": prep_result["quality_score"],
                "time": prep_result["processing_time"]
            },
            "ocr_time": time.time() - start_time,
            "total_time": prep_result["processing_time"] + (time.time() - start_time)
        }
