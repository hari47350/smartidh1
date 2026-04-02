"""
Multi-Angle OCR Processor (FOR TESTING ONLY)
Implements intelligent angle selection based on document type and confidence scores
Based on Windsurf OCR Implementation Prompt
"""

import cv2
import numpy as np
import time
import logging
from typing import Dict, List, Tuple, Any
from pathlib import Path

logger = logging.getLogger(__name__)


class MultiAngleProcessor:
    """
    Process documents at multiple angles to find optimal orientation
    FOR TESTING ONLY - Based on analysis of 32 test cases
    """
    
    def __init__(self, config, universal_ocr):
        self.config = config
        self.universal_ocr = universal_ocr
        self.avoid_angles = config.avoid_rotation_angles
        self.document_angle_preferences = config.document_angle_preferences
        
        logger.info(f"MultiAngleProcessor initialized")
        logger.info(f"Avoiding angles: {self.avoid_angles}")
    
    def get_angles_for_type(self, document_type: str) -> List[int]:
        """
        Get preferred angles for document type
        Based on analysis:
        - ID cards, Passports: [0°, 180°] (75% optimal at 180°)
        - Driving licenses: [0°, 90°] (avoid 270° - 4% confidence)
        - PAN cards: [0°, 180°] (NEVER 270° - 0% confidence failure)
        """
        angles = self.document_angle_preferences.get(
            document_type, 
            self.document_angle_preferences['default']
        )
        
        # Filter out avoided angles
        filtered_angles = [a for a in angles if a not in self.avoid_angles]
        
        logger.info(f"Document type '{document_type}': testing angles {filtered_angles}")
        return filtered_angles
    
    def rotate_image(self, image_path: str, angle: int) -> np.ndarray:
        """Rotate image by specified angle using OpenCV"""
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Could not load image: {image_path}")
        
        if angle == 0:
            return img
        elif angle == 90:
            return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        elif angle == 180:
            return cv2.rotate(img, cv2.ROTATE_180)
        elif angle == 270:
            return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        else:
            # For arbitrary angles, use rotation matrix
            height, width = img.shape[:2]
            center = (width // 2, height // 2)
            matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
            return cv2.warpAffine(img, matrix, (width, height))
    
    def process_optimal_angle(self, image_path: str, document_type: str) -> Dict[str, Any]:
        """
        Process document at multiple angles and select optimal one
        
        Returns:
            {
                'optimal_angle': int,
                'ocr_result': Dict,
                'confidence_improvement': float,
                'all_angles_tested': Dict[int, Dict],
                'processing_time': float
            }
        """
        start_time = time.time()
        
        if not self.config.enable_multi_angle:
            logger.info("Multi-angle processing disabled, using 0° only")
            angles = [0]
        else:
            angles = self.get_angles_for_type(document_type)
        
        results = {}
        
        for angle in angles:
            angle_start = time.time()
            
            try:
                # Rotate image
                rotated_img = self.rotate_image(image_path, angle)
                
                # Save temporary rotated image
                temp_path = f"temp_angle_{angle}_{Path(image_path).stem}.jpg"
                cv2.imwrite(temp_path, rotated_img)
                
                # Run OCR
                ocr_result = self.universal_ocr.extract(temp_path)
                
                # Clean up temp file
                try:
                    Path(temp_path).unlink()
                except:
                    pass
                
                results[angle] = {
                    'confidence': ocr_result.get('confidence', 0),
                    'text': ocr_result.get('text', ''),
                    'ocr_result': ocr_result,
                    'processing_time': time.time() - angle_start
                }
                
                logger.info(f"  Angle {angle}°: confidence={results[angle]['confidence']:.2f}%")
                
            except Exception as e:
                logger.error(f"Error processing angle {angle}°: {str(e)}")
                results[angle] = {
                    'confidence': 0,
                    'text': '',
                    'ocr_result': {'error': str(e)},
                    'processing_time': time.time() - angle_start
                }
        
        # Find optimal angle (highest confidence)
        if not results:
            raise ValueError("No angles could be processed")
        
        optimal_angle = max(results.keys(), key=lambda x: results[x]['confidence'])
        baseline_confidence = results.get(0, {}).get('confidence', 0)
        optimal_confidence = results[optimal_angle]['confidence']
        confidence_improvement = optimal_confidence - baseline_confidence
        
        processing_time = time.time() - start_time
        
        logger.info(f"Optimal angle: {optimal_angle}° (confidence: {optimal_confidence:.2f}%, "
                   f"improvement: {confidence_improvement:+.2f}%)")
        
        return {
            'optimal_angle': optimal_angle,
            'ocr_result': results[optimal_angle]['ocr_result'],
            'confidence_improvement': confidence_improvement,
            'all_angles_tested': results,
            'processing_time': processing_time,
            'document_type': document_type
        }
    
    def calculate_confidence_range(self, all_angles_tested: Dict[int, Dict]) -> float:
        """Calculate variance in confidence across angles"""
        confidences = [result['confidence'] for result in all_angles_tested.values()]
        if len(confidences) < 2:
            return 0.0
        return max(confidences) - min(confidences)
    
    def get_statistics(self, all_angles_tested: Dict[int, Dict]) -> Dict[str, Any]:
        """Get statistical summary of angle testing"""
        confidences = [result['confidence'] for result in all_angles_tested.values()]
        
        return {
            'mean_confidence': np.mean(confidences) if confidences else 0,
            'std_confidence': np.std(confidences) if confidences else 0,
            'min_confidence': min(confidences) if confidences else 0,
            'max_confidence': max(confidences) if confidences else 0,
            'confidence_range': max(confidences) - min(confidences) if confidences else 0,
            'angles_tested': list(all_angles_tested.keys()),
            'best_angle': max(all_angles_tested.keys(), 
                            key=lambda x: all_angles_tested[x]['confidence']) if all_angles_tested else 0
        }
