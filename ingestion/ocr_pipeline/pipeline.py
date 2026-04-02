"""
OCR Pipeline - Main Orchestrator

Coordinates the phased OCR processing pipeline, managing phase transitions
and ensuring proper error handling and logging.
"""

import time
import logging
import os
import hashlib
from typing import Dict, Optional, Any, List
from pathlib import Path

from .config import OCRConfig, config
from .quality_gate import QualityGate
from .metrics import MetricsCollector, ProcessingMetric, metrics_collector
from .confidence import FieldValidator
from .image_canonicalizer import ImageCanonicalizer
from .layout_contract import LayoutContract
from .zone_ocr import ZoneOCR

logger = logging.getLogger(__name__)


class OCRPipeline:
    """Main OCR pipeline orchestrator"""
    
    def __init__(self, config_override: Optional[OCRConfig] = None):
        self.config = config_override or config
        self.quality_gate = QualityGate(self.config)
        self.field_validator = FieldValidator()
        
        # Initialize Phase 0: Image Canonicalizer
        canonicalizer_config = {
            "enabled": True,
            "validate_aspect_ratio": True,
            "normalize_orientation": True
        }
        self.image_canonicalizer = ImageCanonicalizer(canonicalizer_config, dump_dir=self.config.image_dump_dir)
        
        # Initialize Phase 1: Layout Contract
        layout_config = {
            "enabled": self.config.layout_contract_enabled,
            "aspect_ratio_tolerance": self.config.layout_contract_aspect_ratio_tolerance,
            "require_horizontal": self.config.layout_contract_require_horizontal,
            "mask_photo": self.config.layout_contract_mask_photo
        }
        self.layout_contract = LayoutContract(layout_config, dump_dir=self.config.image_dump_dir)
        
        # Initialize Phase 2: Zone OCR
        zone_ocr_config = {
            "enabled": self.config.layout_contract_enabled,
            "mask_photo": self.config.layout_contract_mask_photo,
            "validate_fields": True
        }
        self.zone_ocr = ZoneOCR(zone_ocr_config, dump_dir=self.config.image_dump_dir)
        
        # Initialize metrics
        self.metrics = metrics_collector
        
        # Create directories if needed
        if self.config.save_failed_images:
            Path(self.config.failed_image_path).mkdir(parents=True, exist_ok=True)
        
        if self.config.save_intermediate_results:
            Path(self.config.intermediate_results_path).mkdir(parents=True, exist_ok=True)
        
        logger.info(f"OCR Pipeline initialized with phases: {self.config.enabled_phases}")
    
    def process(self, 
                image_path: str, 
                document_type: Optional[str] = None,
                context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Process an image through the OCR pipeline
        
        Args:
            image_path: Path to the image file
            document_type: Optional known document type
            context: Additional context for processing
            
        Returns:
            Dict containing processing results
        """
        start_time = time.time()
        processing_id = self._generate_processing_id(image_path)
        
        logger.info(f"Starting OCR processing: {processing_id}")
        
        # Initialize result
        result = {
            "processing_id": processing_id,
            "status": "processing",
            "phase_used": None,
            "text": "",
            "confidence": 0,
            "fields": {},
            "quality": None,
            "processing_time": {},
            "errors": [],
            "warnings": [],
            "metadata": {
                "file_size": os.path.getsize(image_path) if os.path.exists(image_path) else 0,
                "document_type": document_type,
                "context": context or {}
            }
        }
        
        # Phase 0: Image Canonicalization
        logger.info("Phase 0: Image Canonicalization")
        canonical_result = self.image_canonicalizer.canonicalize(image_path, processing_id)
        if not canonical_result["success"]:
            result["errors"].append(f"Image canonicalization failed: {canonical_result.get('error', 'Unknown error')}")
            result["status"] = "failed"
            return result
        
        # Add canonicalization info to result
        result["canonicalization"] = {
            "success": canonical_result["success"],
            "aspect_ratio": canonical_result.get("aspect_ratio", 0),
            "aspect_ratio_valid": canonical_result.get("aspect_ratio_valid", False),
            "orientation_applied": canonical_result.get("orientation_applied", False),
            "exif_result": canonical_result.get("exif_result", {}),
            "processing_time": canonical_result.get("processing_time", 0)
        }
        
        # Use canonicalized image for all downstream processing
        canonical_path = canonical_result["canonical_path"]
        
        # Phase 1: Geometry & Layout Validation
        logger.info("Phase 1: Geometry & Layout Validation")
        layout_result = self.layout_contract.process_layout(canonical_path, processing_id)
        if not layout_result["success"]:
            result["errors"].append(f"Layout validation failed: {layout_result.get('error', 'Unknown error')}")
            result["status"] = "layout_failed"
            # Don't fail completely, continue with regular OCR
            layout_failed = True
        else:
            layout_failed = False
        
        # Add layout validation info to result
        result["layout_validation"] = {
            "success": layout_result.get("success", False),
            "geometry_valid": layout_result.get("geometry_valid", False),
            "aspect_ratio": layout_result.get("aspect_ratio", 0),
            "corners_detected": layout_result.get("corners_detected", False),
            "photo_detected": layout_result.get("photo_detected", False),
            "layout_zones": layout_result.get("layout_zones", {}),
            "processing_time": layout_result.get("processing_time", 0)
        }
        
        # Phase 2: Zone-based OCR (if layout validation succeeded)
        if not layout_failed and layout_result.get("success"):
            logger.info("Phase 2: Zone-based OCR")
            zone_ocr_result = self.zone_ocr.process_zones(canonical_path, layout_result.get("layout_zones", {}), processing_id)
            
            if zone_ocr_result.get("success"):
                # Use zone-based OCR results
                result["text"] = zone_ocr_result.get("combined_text", "")
                result["confidence"] = zone_ocr_result.get("overall_confidence", 0)
                result["phase_used"] = "zone_ocr"
                result["status"] = "completed"
                
                # Add zone OCR info
                result["zone_ocr"] = {
                    "success": zone_ocr_result["success"],
                    "zone_results": zone_ocr_result.get("zone_results", {}),
                    "validated_fields": zone_ocr_result.get("validated_fields", {}),
                    "processing_time": zone_ocr_result.get("processing_time", 0)
                }
                
                # Add validated fields to main result
                validated_fields = zone_ocr_result.get("validated_fields", {})
                if validated_fields:
                    # Flatten validated fields for easier access
                    for zone_name, zone_fields in validated_fields.items():
                        for field_name, field_data in zone_fields.items():
                            if field_data.get("valid") and field_data.get("value"):
                                result[f"extracted_{field_name}"] = field_data["value"]
                
                logger.info(f"Zone OCR completed: confidence={result['confidence']:.1f}%")
                
                self._record_metric(result, start_time)
                return result
            else:
                logger.warning(f"Zone OCR failed: {zone_ocr_result.get('error')}")
                layout_failed = True
        
        try:
            # Phase 0: Quality Gate (uses canonicalized image)
            if self.config.is_phase_enabled(0):
                phase_start = time.time()
                quality_result = self.quality_gate.assess(canonical_path)
                result["processing_time"]["phase_0"] = time.time() - phase_start
                result["quality"] = quality_result
                
                if not quality_result["passed"]:
                    result["status"] = "rejected"
                    result["errors"] = quality_result["recommendations"]
                    logger.warning(f"Quality gate rejected: {processing_id}")
                    
                    # Save failed image if configured
                    if self.config.save_failed_images:
                        self._save_failed_image(image_path, processing_id, quality_result)
                    
                    self._record_metric(result, start_time)
                    return result
                
                # Log quality score
                logger.info(f"Quality score: {quality_result['quality_score']:.1f} for {processing_id}")
            
            # Phase 1: Universal OCR (Fast Path) - uses orientation-corrected image
            if self.config.is_phase_enabled(1):
                phase_result = self._phase_1_universal_ocr(canonical_path)
                result["processing_time"]["phase_1"] = phase_result["time"]
                
                if phase_result["success"]:
                    result["text"] = phase_result["text"]
                    result["confidence"] = phase_result["confidence"]
                    result["phase_used"] = 1
                    
                    # Check if we need to escalate to Phase 2
                    should_escalate = False
                    
                    # Escalate if confidence is low
                    if phase_result["confidence"] < self.config.phase_1_confidence_threshold:
                        should_escalate = True
                        logger.info(f"Phase 1 confidence low ({phase_result['confidence']}), escalating to Phase 2")
                    
                    # Escalate if we have a known document type and Phase 2 is enabled
                    if document_type and self.config.is_phase_enabled(2) and self.config.phase_2_roi_detection:
                        should_escalate = True
                        logger.info(f"Known document type ({document_type}), using Phase 2 for better extraction")
                    
                    if should_escalate and self.config.is_phase_enabled(2):
                        # Try Phase 2
                        phase2_result = self._phase_2_document_aware_ocr(canonical_path, document_type)
                        result["processing_time"]["phase_2"] = phase2_result["time"]
                        
                        if phase2_result["success"]:
                            # Use Phase 2 results if better
                            if (phase2_result["confidence"] > phase_result["confidence"] or
                                phase2_result.get("field_confidence", 0) > phase_result["confidence"]):
                                result["text"] = phase2_result["text"]
                                result["confidence"] = phase2_result["confidence"]
                                result["phase_used"] = 2
                                result["fields"] = phase2_result.get("fields", {})
                                result["roi_count"] = phase2_result.get("roi_count", 0)
                                logger.info(f"Phase 2 provided better results")
                                
                                # Check if Phase 3 could improve further
                                if (phase2_result["confidence"] < self.config.phase_2_confidence_threshold and 
                                    self.config.is_phase_enabled(3)):
                                    logger.info(f"Phase 2 confidence still low ({phase2_result['confidence']}), trying Phase 3")
                                    phase3_result = self._phase_3_aggressive_preprocessing(image_path, document_type)
                                    result["processing_time"]["phase_3"] = phase3_result["time"]
                                    
                                    if phase3_result["success"] and phase3_result["confidence"] > phase2_result["confidence"]:
                                        result["text"] = phase3_result["text"]
                                        result["confidence"] = phase3_result["confidence"]
                                        result["phase_used"] = 3
                                        result["preprocessing"] = phase3_result.get("preprocessing", {})
                                        logger.info(f"Phase 3 improved confidence to {phase3_result['confidence']}")
                        else:
                            result["warnings"].append("Phase 2 failed, using Phase 1 results")
                            result["errors"].extend(phase2_result.get("errors", []))
                            
                            # Try Phase 3 as fallback
                            if self.config.is_phase_enabled(3):
                                logger.info("Phase 2 failed, trying Phase 3")
                                phase3_result = self._phase_3_aggressive_preprocessing(image_path, document_type)
                                result["processing_time"]["phase_3"] = phase3_result["time"]
                                
                                if phase3_result["success"]:
                                    result["text"] = phase3_result["text"]
                                    result["confidence"] = phase3_result["confidence"]
                                    result["phase_used"] = 3
                                    result["preprocessing"] = phase3_result.get("preprocessing", {})
                    elif not should_escalate and phase_result["confidence"] < self.config.phase_1_confidence_threshold:
                        result["warnings"].append("Low confidence extraction")
                else:
                    result["errors"].extend(phase_result.get("errors", []))
                    # Try Phase 2 if Phase 1 failed
                    if self.config.is_phase_enabled(2) and document_type:
                        logger.info("Phase 1 failed, trying Phase 2")
                        phase2_result = self._phase_2_document_aware_ocr(canonical_path, document_type)
                        result["processing_time"]["phase_2"] = phase2_result["time"]
                        
                        if phase2_result["success"]:
                            result["text"] = phase2_result["text"]
                            result["confidence"] = phase2_result["confidence"]
                            result["phase_used"] = 2
                            result["fields"] = phase2_result.get("fields", {})
                        else:
                            # Try Phase 3 if Phase 2 also failed
                            if self.config.is_phase_enabled(3):
                                logger.info("Phase 2 failed, trying Phase 3 (aggressive preprocessing)")
                                phase3_result = self._phase_3_aggressive_preprocessing(image_path, document_type)
                                result["processing_time"]["phase_3"] = phase3_result["time"]
                                
                                if phase3_result["success"]:
                                    result["text"] = phase3_result["text"]
                                    result["confidence"] = phase3_result["confidence"]
                                    result["phase_used"] = 3
                                    result["preprocessing"] = phase3_result.get("preprocessing", {})
                                    
                                    # Try Phase 4 if confidence still low
                                    if phase3_result["confidence"] < self.config.phase_3_confidence_threshold and self.config.is_phase_enabled(4):
                                        logger.info("Phase 3 confidence low, trying Phase 4 (ensemble)")
                                        phase4_result = self._phase_4_ensemble_ocr(canonical_path)
                                        result["processing_time"]["phase_4"] = phase4_result["time"]
                                        
                                        if phase4_result["success"] and phase4_result["confidence"] > phase3_result["confidence"]:
                                            result["text"] = phase4_result["text"]
                                            result["confidence"] = phase4_result["confidence"]
                                            result["phase_used"] = 4
                                            result["ensemble"] = phase4_result
                                else:
                                    # Phase 3 failed, try Phase 4
                                    if self.config.is_phase_enabled(4):
                                        logger.info("Phase 3 failed, trying Phase 4 (ensemble)")
                                        phase4_result = self._phase_4_ensemble_ocr(canonical_path)
                                        result["processing_time"]["phase_4"] = phase4_result["time"]
                                        
                                        if phase4_result["success"]:
                                            result["text"] = phase4_result["text"]
                                            result["confidence"] = phase4_result["confidence"]
                                            result["phase_used"] = 4
                                            result["ensemble"] = phase4_result
                                        else:
                                            result["status"] = "failed"
                                            result["errors"].extend(phase4_result.get("errors", []))
                                    else:
                                        result["status"] = "failed"
                                        result["errors"].extend(phase3_result.get("errors", []))
                            else:
                                result["status"] = "failed"
                                result["errors"].extend(phase2_result.get("errors", []))
                    else:
                        # Try Phase 3 directly if Phase 2 not available
                        if self.config.is_phase_enabled(3):
                            logger.info("Trying Phase 3 (aggressive preprocessing)")
                            phase3_result = self._phase_3_aggressive_preprocessing(image_path, document_type)
                            result["processing_time"]["phase_3"] = phase3_result["time"]
                            
                            if phase3_result["success"]:
                                result["text"] = phase3_result["text"]
                                result["confidence"] = phase3_result["confidence"]
                                result["phase_used"] = 3
                                result["preprocessing"] = phase3_result.get("preprocessing", {})
                            else:
                                # Try Phase 4 as last resort
                                if self.config.is_phase_enabled(4):
                                    logger.info("Phase 3 failed, trying Phase 4 (ensemble)")
                                    phase4_result = self._phase_4_ensemble_ocr(canonical_path)
                                    result["processing_time"]["phase_4"] = phase4_result["time"]
                                    
                                    if phase4_result["success"]:
                                        result["text"] = phase4_result["text"]
                                        result["confidence"] = phase4_result["confidence"]
                                        result["phase_used"] = 4
                                        result["ensemble"] = phase4_result
                                    else:
                                        result["status"] = "failed"
                                        result["errors"].extend(phase4_result.get("errors", []))
                                else:
                                    result["status"] = "failed"
                                    result["errors"].extend(phase3_result.get("errors", []))
                        elif self.config.is_phase_enabled(4):
                            # Try Phase 4 directly
                            logger.info("Trying Phase 4 (ensemble)")
                            phase4_result = self._phase_4_ensemble_ocr(canonical_path)
                            result["processing_time"]["phase_4"] = phase4_result["time"]
                            
                            if phase4_result["success"]:
                                result["text"] = phase4_result["text"]
                                result["confidence"] = phase4_result["confidence"]
                                result["phase_used"] = 4
                                result["ensemble"] = phase4_result
                                
                                # Try Phase 5 if confidence still low
                                if phase4_result["confidence"] < self.config.phase_4_confidence_threshold and self.config.is_phase_enabled(5):
                                    logger.info("Phase 4 confidence low, trying Phase 5 (LLM Assist)")
                                    phase5_result = self._phase_5_llm_assist(
                                        result["text"], 
                                        document_type,
                                        result
                                    )
                                    result["processing_time"]["phase_5"] = phase5_result["time"]
                                    
                                    if phase5_result["success"] and phase5_result["confidence"] > phase4_result["confidence"]:
                                        result["text"] = phase5_result["text"]
                                        result["confidence"] = phase5_result["confidence"]
                                        result["phase_used"] = 5
                                        result["llm_assist"] = phase5_result
                                        if phase5_result.get("document_type"):
                                            result["document_type"] = phase5_result["document_type"]
                                        if phase5_result.get("fields"):
                                            result["fields"] = phase5_result["fields"]
                            else:
                                # Phase 4 failed, try Phase 5
                                if self.config.is_phase_enabled(5):
                                    logger.info("Phase 4 failed, trying Phase 5 (LLM Assist)")
                                    phase5_result = self._phase_5_llm_assist(
                                        result.get("text", ""), 
                                        document_type,
                                        result
                                    )
                                    result["processing_time"]["phase_5"] = phase5_result["time"]
                                    
                                    if phase5_result["success"]:
                                        result["text"] = phase5_result["text"]
                                        result["confidence"] = phase5_result["confidence"]
                                        result["phase_used"] = 5
                                        result["llm_assist"] = phase5_result
                                        if phase5_result.get("document_type"):
                                            result["document_type"] = phase5_result["document_type"]
                                        if phase5_result.get("fields"):
                                            result["fields"] = phase5_result["fields"]
                                    else:
                                        result["status"] = "failed"
                                        result["errors"].extend(phase5_result.get("errors", []))
                                else:
                                    result["status"] = "failed"
                                    result["errors"].extend(phase4_result.get("errors", []))
                        else:
                            result["status"] = "failed"
            
            # Field extraction
            if result["text"] and document_type:
                # Use Phase 2 fields if available, otherwise extract from text
                if not result.get("fields"):
                    field_start = time.time()
                    extracted_fields = self.field_validator.extract_fields(
                        result["text"], 
                        document_type
                    )
                    result["processing_time"]["field_extraction"] = time.time() - field_start
                    result["fields"] = extracted_fields
                else:
                    # Phase 2 already provided fields, just validate them
                    result["processing_time"]["field_extraction"] = 0
                
                # Validate extraction
                validation = self.field_validator.validate_extraction(
                    result["fields"], 
                    document_type
                )
                result["validation"] = validation
                
                # Adjust overall confidence based on field validation
                if validation["overall_confidence"] > 0:
                    result["confidence"] = (result["confidence"] + validation["overall_confidence"]) / 2
            
            result["status"] = "completed"
            
        except Exception as e:
            logger.error(f"Pipeline error for {processing_id}: {str(e)}", exc_info=True)
            result["status"] = "error"
            result["errors"].append(str(e))
        
        # Calculate total processing time
        result["total_time"] = time.time() - start_time
        
        # Record metrics
        self._record_metric(result, start_time)
        
        logger.info(f"Completed OCR processing: {processing_id} in {result['total_time']:.2f}s")
        
        return result
    
    def _detect_and_correct_orientation(self, image_path: str, processing_id: str) -> Dict[str, Any]:
        """Detect and correct image orientation at the beginning of the pipeline"""
        try:
            from .orientation import OrientationDetector
            
            detector = OrientationDetector(self.config)
            return detector.detect_and_correct(image_path, processing_id)
            
        except Exception as e:
            logger.error(f"Orientation detection failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "corrected_path": image_path,
                "angle_detected": 0,
                "confidence": 0,
                "rotated": False,
                "processing_time": 0
            }
    
    def _phase_1_universal_ocr(self, image_path: str) -> Dict[str, Any]:
        """Phase 1: Universal OCR - Fast processing for clear documents"""
        start_time = time.time()
        
        try:
            # Import here to avoid circular imports
            from .universal_ocr import UniversalOCR
            
            ocr = UniversalOCR(self.config)
            result = ocr.extract(image_path)
            
            return {
                "success": True,
                "text": result.get("text", ""),
                "confidence": result.get("confidence", 0),
                "words": result.get("words", []),
                "time": time.time() - start_time
            }
            
        except Exception as e:
            logger.error(f"Phase 1 OCR failed: {str(e)}")
            return {
                "success": False,
                "errors": [str(e)],
                "time": time.time() - start_time
            }
    
    def _phase_2_document_aware_ocr(self, image_path: str, document_type: str) -> Dict[str, Any]:
        """Phase 2: Document-aware OCR - Optimized for specific document types"""
        start_time = time.time()
        
        try:
            # Import here to avoid circular imports
            from .document_ocr import DocumentAwareOCR
            
            ocr = DocumentAwareOCR(self.config)
            result = ocr.extract(image_path, document_type)
            
            return {
                "success": True,
                "text": result.get("text", ""),
                "confidence": result.get("confidence", 0),
                "fields": result.get("fields", {}),
                "field_confidence": result.get("field_confidence", 0),
                "roi_count": result.get("roi_count", 0),
                "time": time.time() - start_time
            }
            
        except Exception as e:
            logger.error(f"Phase 2 OCR failed: {str(e)}")
            return {
                "success": False,
                "errors": [str(e)],
                "time": time.time() - start_time
            }
    
    def _phase_3_aggressive_preprocessing(self, image_path: str, document_type: Optional[str] = None) -> Dict[str, Any]:
        """Phase 3: Aggressive preprocessing for difficult images"""
        start_time = time.time()
        
        try:
            from .preprocessing import PreprocessingPipeline
            
            pipeline = PreprocessingPipeline(self.config)
            result = pipeline.process_with_ocr(image_path, document_type)
            
            return {
                "success": result.get("success", False),
                "text": result.get("text", ""),
                "confidence": result.get("confidence", 0),
                "preprocessing": result.get("preprocessing", {}),
                "time": time.time() - start_time
            }
            
        except Exception as e:
            logger.error(f"Phase 3 preprocessing failed: {str(e)}")
            return {
                "success": False,
                "errors": [str(e)],
                "time": time.time() - start_time
            }
    
    def _phase_4_ensemble_ocr(self, image_path: str) -> Dict[str, Any]:
        """Phase 4: Multi-OCR Ensemble - Combine multiple engines"""
        start_time = time.time()
        
        try:
            from .ensemble_ocr import EnsembleOCR
            
            ensemble = EnsembleOCR(self.config)
            result = ensemble.extract(image_path)
            
            return {
                "success": result.get("success", False),
                "text": result.get("text", ""),
                "confidence": result.get("confidence", 0),
                "method": result.get("method", ""),
                "engines_used": result.get("engines_used", []),
                "voted_fields": result.get("voted_fields", {}),
                "engine_results": result.get("engine_results", {}),
                "time": time.time() - start_time
            }
            
        except Exception as e:
            logger.error(f"Phase 4 ensemble OCR failed: {str(e)}")
            return {
                "success": False,
                "errors": [str(e)],
                "time": time.time() - start_time
            }
    
    def _phase_5_llm_assist(self, 
                        text: str, 
                        document_type: Optional[str] = None,
                        previous_results: Optional[Dict] = None) -> Dict[str, Any]:
        """Phase 5: LLM Assist - Final fallback with AI assistance"""
        start_time = time.time()
        
        try:
            from .llm_assist import LLMAssist
            
            llm = LLMAssist(self.config)
            
            if not llm.is_available():
                return {
                    "success": False,
                    "errors": ["LLM not available"],
                    "time": time.time() - start_time
                }
            
            result = llm.process_document(text, document_type, previous_results)
            
            return {
                "success": result.get("success", False),
                "text": result.get("corrected_text", text),
                "confidence": result.get("confidence", 0),
                "document_type": result.get("document_type", document_type),
                "fields": result.get("extracted_fields", {}),
                "corrections": result.get("corrections", []),
                "reasoning": result.get("reasoning", ""),
                "llm_calls": result.get("llm_calls", 0),
                "time": time.time() - start_time
            }
            
        except Exception as e:
            logger.error(f"Phase 5 LLM Assist failed: {str(e)}")
            return {
                "success": False,
                "errors": [str(e)],
                "time": time.time() - start_time
            }
    
    def _generate_processing_id(self, image_path: str) -> str:
        """Generate unique processing ID"""
        timestamp = str(int(time.time()))
        path_hash = hashlib.md5(image_path.encode()).hexdigest()[:8]
        return f"ocr_{timestamp}_{path_hash}"
    
    def _save_failed_image(self, image_path: str, processing_id: str, quality_result: Dict):
        """Save failed image with metadata for analysis"""
        try:
            import shutil
            
            # Create filename
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{processing_id}_{timestamp}.jpg"
            dest_path = os.path.join(self.config.failed_image_path, filename)
            
            # Copy image
            shutil.copy2(image_path, dest_path)
            
            # Save metadata
            metadata_path = dest_path.replace('.jpg', '.json')
            import json
            with open(metadata_path, 'w') as f:
                json.dump({
                    "processing_id": processing_id,
                    "quality_result": quality_result,
                    "original_path": image_path,
                    "timestamp": time.time()
                }, f, indent=2)
            
            logger.info(f"Saved failed image: {filename}")
            
        except Exception as e:
            logger.error(f"Failed to save failed image: {str(e)}")
    
    def _record_metric(self, result: Dict, start_time: float):
        """Record processing metrics"""
        metric = ProcessingMetric(
            timestamp=start_time,
            document_type=result["metadata"].get("document_type"),
            phase_used=result.get("phase_used"),
            confidence=result.get("confidence"),
            processing_time=result.get("total_time", 0),
            status=result.get("status"),
            quality_score=result.get("quality", {}).get("quality_score", 0) if result.get("quality") else 0,
            error_type=result["errors"][0] if result["errors"] else None,
            file_size=result["metadata"].get("file_size")
        )
        
        self.metrics.record_processing(metric)
    
    def get_metrics(self) -> Dict:
        """Get pipeline metrics"""
        return self.metrics.get_aggregated_metrics().__dict__
    
    def reset_metrics(self):
        """Reset pipeline metrics"""
        self.metrics.reset_metrics()


# Convenience function for quick usage
def process_image(image_path: str, 
                 document_type: Optional[str] = None,
                 config_override: Optional[OCRConfig] = None) -> Dict[str, Any]:
    """
    Convenience function to process an image through the OCR pipeline
    
    Args:
        image_path: Path to the image file
        document_type: Optional known document type
        config_override: Optional configuration override
        
    Returns:
        Processing result dictionary
    """
    pipeline = OCRPipeline(config_override)
    return pipeline.process(image_path, document_type)
