# OCR Implementation Plan - Step-by-Step Guide

**Document Version:** 1.0  
**Date:** January 31, 2026  
**Status:** Ready for Implementation

---

## 🎯 Executive Summary

This document provides a detailed, step-by-step implementation guide for evolving the current OCR system into a production-grade, phased pipeline. Each step includes specific code changes, tests, and rollback procedures.

---

## 📋 Prerequisites

### Environment Setup
```bash
# Create feature branch
git checkout -b feature/phased-ocr-pipeline

# Install additional dependencies
pip install opencv-python-headless scikit-image pydantic-settings
```

### Backup Current System
```bash
# Tag current state
git tag -a "pre-ocr-upgrade" -m "State before OCR pipeline upgrade"
```

---

## 🚀 Phase 0: Input Quality Gate

### Step 0.1: Create Configuration System
```python
# ingestion/ocr_pipeline/config.py
from pydantic import BaseSettings
from typing import List

class OCRConfig(BaseSettings):
    # Quality thresholds
    min_dpi: int = 150
    blur_threshold: float = 100.0
    max_file_size_mb: int = 10
    
    # Phase settings
    enabled_phases: List[int] = [0, 1, 2, 3]
    confidence_thresholds: dict = {
        "phase_1": 70,
        "phase_2": 60,
        "field_level": 50
    }
    
    # Timeouts (seconds)
    phase_timeouts: dict = {
        "phase_1": 2.0,
        "phase_2": 5.0,
        "phase_3": 10.0
    }
    
    class Config:
        env_file = ".env"
        env_prefix = "OCR_"

# Global config instance
config = OCRConfig()
```

### Step 0.2: Implement Quality Gate
```python
# ingestion/ocr_pipeline/quality_gate.py
import cv2
import numpy as np
from PIL import Image
from typing import Dict, Tuple

class QualityGate:
    def __init__(self, config: OCRConfig):
        self.config = config
    
    def assess(self, image_path: str) -> Dict:
        """Perform quality assessment"""
        results = {
            "passed": True,
            "checks": {},
            "recommendations": []
        }
        
        # Load image
        img = cv2.imread(image_path)
        if img is None:
            results["passed"] = False
            results["checks"]["load_error"] = False
            return results
        
        # Check resolution
        dpi = self._estimate_dpi(img)
        results["checks"]["dpi"] = dpi
        if dpi < self.config.min_dpi:
            results["passed"] = False
            results["recommendations"].append(f"Low resolution: {dpi} DPI")
        
        # Check blur
        blur_score = cv2.Laplacian(img, cv2.CV_64F).var()
        results["checks"]["blur_score"] = blur_score
        if blur_score < self.config.blur_threshold:
            results["passed"] = False
            results["recommendations"].append(f"Image too blurry: {blur_score}")
        
        # Check orientation
        orientation = self._detect_orientation(img)
        results["checks"]["orientation"] = orientation
        if orientation not in [0, 90, 180, 270]:
            results["recommendations"].append(f"Unusual orientation: {orientation}°")
        
        return results
    
    def _estimate_dpi(self, img: np.ndarray) -> int:
        """Estimate DPI from image dimensions"""
        h, w = img.shape[:2]
        # Assume standard A4 (210x297mm) if no metadata
        estimated_dpi = int(w * 25.4 / 210)  # Width in pixels / 210mm * 25.4mm/inch
        return estimated_dpi
    
    def _detect_orientation(self, img: np.ndarray) -> int:
        """Detect image orientation using text lines"""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLines(edges, 1, np.pi/180, 100)
        
        if lines is None:
            return 0
        
        angles = []
        for rho, theta in lines[:, 0]:
            angle = theta * 180 / np.pi
            if angle > 45:
                angle = 90 - angle
            angles.append(angle)
        
        if angles:
            median_angle = np.median(angles)
            return int(round(median_angle))
        
        return 0
```

### Step 0.3: Update Worker to Use Quality Gate
```python
# ingestion/worker.py (partial update)
from .ocr_pipeline.quality_gate import QualityGate
from .ocr_pipeline.config import config

def run_worker(file_path: str) -> dict:
    # Existing code...
    
    # Add quality check for images
    if file_ext in ['.png', '.jpg', '.jpeg']:
        quality_gate = QualityGate(config)
        quality_result = quality_gate.assess(file_path)
        
        if not quality_result["passed"]:
            return {
                "status": "rejected",
                "reason": "Quality check failed",
                "details": quality_result["recommendations"]
            }
    
    # Continue with existing processing...
```

### Step 0.4: Test Quality Gate
```python
# tests/test_quality_gate.py
import pytest
from ingestion.ocr_pipeline.quality_gate import QualityGate
from ingestion.ocr_pipeline.config import OCRConfig

def test_quality_gate_clear_image():
    config = OCRConfig()
    gate = QualityGate(config)
    
    # Test with clear image
    result = gate.assess("test_data/clear_image.jpg")
    assert result["passed"] == True
    assert result["checks"]["dpi"] >= 150

def test_quality_gate_blurry_image():
    config = OCRConfig()
    gate = QualityGate(config)
    
    # Test with blurry image
    result = gate.assess("test_data/blurry_image.jpg")
    assert result["passed"] == False
    assert "blurry" in result["recommendations"][0].lower()
```

---

## 🚀 Phase 1: Universal OCR

### Step 1.1: Refactor Text Extractor
```python
# ingestion/ocr_pipeline/universal_ocr.py
import pytesseract
from PIL import Image
import cv2
from typing import Dict, Tuple

class UniversalOCR:
    def __init__(self, config: OCRConfig):
        self.config = config
    
    def extract(self, image_path: str) -> Dict:
        """Fast OCR for clear documents"""
        # Load and preprocess
        img = cv2.imread(image_path)
        processed = self._preprocess(img)
        
        # OCR with confidence
        data = pytesseract.image_to_data(
            processed,
            config='--psm 6 -c tessedit_create_hocr=1',
            output_type=pytesseract.Output.DICT
        )
        
        # Extract text with confidence
        result = {
            "text": "",
            "confidence": 0,
            "words": []
        }
        
        confidences = []
        for i in range(len(data['text'])):
            if int(data['conf'][i]) > 0:
                word = data['text'][i].strip()
                if word:
                    result["words"].append({
                        "text": word,
                        "confidence": int(data['conf'][i]),
                        "bbox": (
                            data['left'][i],
                            data['top'][i],
                            data['left'][i] + data['width'][i],
                            data['top'][i] + data['height'][i]
                        )
                    })
                    confidences.append(int(data['conf'][i]))
                    result["text"] += word + " "
        
        if confidences:
            result["confidence"] = sum(confidences) / len(confidences)
        
        return result
    
    def _preprocess(self, img: np.ndarray) -> np.ndarray:
        """Minimal preprocessing for speed"""
        # Grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Resize if too large
        h, w = gray.shape
        if max(h, w) > 2000:
            scale = 2000 / max(h, w)
            gray = cv2.resize(gray, None, fx=scale, fy=scale)
        
        return gray
```

### Step 1.2: Create Pipeline Orchestrator
```python
# ingestion/ocr_pipeline/pipeline.py
from typing import Dict, Optional
from .config import config
from .quality_gate import QualityGate
from .universal_ocr import UniversalOCR
from .confidence import FieldValidator

class OCRPipeline:
    def __init__(self):
        self.config = config
        self.quality_gate = QualityGate(config)
        self.universal_ocr = UniversalOCR(config)
        self.validator = FieldValidator()
    
    def process(self, image_path: str, document_type: Optional[str] = None) -> Dict:
        """Main pipeline orchestrator"""
        result = {
            "status": "processing",
            "phase_used": None,
            "text": "",
            "confidence": 0,
            "fields": {},
            "processing_time": {},
            "errors": []
        }
        
        import time
        start_time = time.time()
        
        try:
            # Phase 0: Quality Gate
            if 0 in self.config.enabled_phases:
                quality = self.quality_gate.assess(image_path)
                if not quality["passed"]:
                    result["status"] = "rejected"
                    result["errors"] = quality["recommendations"]
                    return result
                result["quality"] = quality["checks"]
            
            # Phase 1: Universal OCR
            if 1 in self.config.enabled_phases:
                phase_start = time.time()
                ocr_result = self.universal_ocr.extract(image_path)
                result["processing_time"]["phase_1"] = time.time() - phase_start
                
                result["text"] = ocr_result["text"]
                result["confidence"] = ocr_result["confidence"]
                result["phase_used"] = 1
                
                # Check if we need to escalate
                if ocr_result["confidence"] < self.config.confidence_thresholds["phase_1"]:
                    if 2 in self.config.enabled_phases:
                        # Would call Phase 2 here
                        pass
            
            # Field extraction
            if result["text"] and document_type:
                result["fields"] = self.validator.extract_fields(
                    result["text"], 
                    document_type,
                    ocr_result.get("words", [])
                )
            
            result["status"] = "completed"
            
        except Exception as e:
            result["status"] = "error"
            result["errors"].append(str(e))
        
        result["total_time"] = time.time() - start_time
        return result
```

### Step 1.3: Update Test Upload to Use Pipeline
```python
# documents/test_upload.py (update)
from ingestion.ocr_pipeline.pipeline import OCRPipeline

# In the test_upload function:
if ext in {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'}:
    pipeline = OCRPipeline()
    pipeline_result = pipeline.process(tmp_path, classification)
    
    result["extracted_text"] = pipeline_result["text"]
    result["ocr_confidence"] = pipeline_result["confidence"]
    result["phase_used"] = pipeline_result["phase_used"]
    result["extracted_fields"] = pipeline_result["fields"]
```

---

## 🚀 Phase 2: Document-Aware OCR (Implementation Outline)

### Key Components to Implement:
1. **ROI Detection** for common fields
2. **Document-specific PSM** configurations
3. **Field-level confidence** tracking
4. **Smart cropping** for better accuracy

```python
# ingestion/ocr_pipeline/document_ocr.py
class DocumentAwareOCR:
    PSM_CONFIGS = {
        "id_card": "--psm 7",  # Single text line
        "passport": "--psm 6",  # Uniform block
        "form": "--psm 11",  # Sparse text
        "table": "--psm 6"  # Uniform block
    }
    
    def extract_with_roi(self, image_path: str, document_type: str):
        # Detect regions of interest
        rois = self.detect_rois(image_path, document_type)
        
        # Extract text from each ROI
        field_results = {}
        for field_name, roi in rois.items():
            cropped = self.crop_roi(image_path, roi)
            text = self.ocr_roi(cropped, document_type)
            field_results[field_name] = text
        
        return field_results
```

---

## 📊 Monitoring & Telemetry

### Step 1: Add Metrics Collection
```python
# ingestion/ocr_pipeline/metrics.py
from dataclasses import dataclass
from typing import Dict, List
import time

@dataclass
class OCRMetrics:
    phase_hit_rates: Dict[int, float]
    average_confidence: float
    processing_times: Dict[str, float]
    error_rates: Dict[str, float]
    
class MetricsCollector:
    def __init__(self):
        self.metrics = []
    
    def record_processing(self, result: Dict):
        """Record each processing result"""
        self.metrics.append({
            "timestamp": time.time(),
            "phase_used": result.get("phase_used"),
            "confidence": result.get("confidence"),
            "processing_time": result.get("total_time"),
            "status": result.get("status"),
            "document_type": result.get("document_type")
        })
    
    def get_summary(self) -> OCRMetrics:
        """Calculate summary metrics"""
        # Implementation for calculating averages, rates, etc.
        pass
```

---

## 🧪 Testing Strategy

### Unit Tests per Phase
```bash
# Run tests for each phase
pytest tests/test_phase_0_quality_gate.py
pytest tests/test_phase_1_universal_ocr.py
pytest tests/test_phase_2_document_ocr.py
```

### Integration Tests
```python
# tests/test_pipeline_integration.py
def test_end_to_end_pipeline():
    pipeline = OCRPipeline()
    
    # Test with various document types
    test_cases = [
        ("clear_aadhaar.jpg", "id_card"),
        ("blurry_passport.jpg", "passport"),
        ("warranty_card.jpg", "warranty_document")
    ]
    
    for image, expected_type in test_cases:
        result = pipeline.process(image, expected_type)
        assert result["status"] == "completed"
        assert result["confidence"] > 70
```

### A/B Testing Framework
```python
# Enable feature flag for gradual rollout
OCR_ENABLE_PHASED_PIPELINE = os.getenv("OCR_ENABLE_PHASED_PIPELINE", "false")

if OCR_ENABLE_PHASED_PIPELINE == "true":
    # Use new pipeline
    result = pipeline.process(image_path)
else:
    # Use old method
    result = old_ocr_method(image_path)
```

---

## 🔄 Rollback Plan

### Immediate Rollback
```bash
# Disable new pipeline
export OCR_ENABLE_PHASED_PIPELINE=false

# Or revert to specific commit
git checkout pre-ocr-upgrade
```

### Gradual Rollback
1. Disable higher phases first (4, 3, 2)
2. Monitor impact
3. Roll back Phase 1 if needed
4. Keep Phase 0 (quality gate) as it's non-breaking

---

## 📅 Implementation Timeline

| Week | Tasks | Deliverables |
|------|-------|--------------|
| 1 | Phase 0 + Config | Quality gate, config system |
| 2 | Phase 1 + Pipeline | Universal OCR, orchestrator |
| 3 | Phase 2 | Document-aware OCR |
| 4 | Testing & Monitoring | Test suite, metrics dashboard |
| 5 | Phase 3 | Aggressive preprocessing |
| 6 | Phases 4 & 5 | Ensemble, LLM assist (optional) |

---

## ✅ Success Criteria

### Must Have
- [ ] All existing functionality preserved
- [ ] 20% improvement in extraction accuracy
- [ ] Processing time under 5 seconds average
- [ ] 99.9% uptime during rollout

### Nice to Have
- [ ] Real-time monitoring dashboard
- [ ] Automatic quality reports
- [ ] ML model for confidence prediction
- [ ] Mobile app integration

---

## 🚨 Risk Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Performance degradation | Medium | High | Feature flags, monitoring |
| Accuracy regression | Low | High | A/B testing, gradual rollout |
| Integration issues | Low | Medium | Comprehensive testing |
| Resource consumption | Medium | Medium | Configurable timeouts |

---

## 📝 Next Steps

1. **Review and approve** this implementation plan
2. **Set up testing environment**
3. **Create feature branch**
4. **Start with Phase 0 implementation**
5. **Establish baseline metrics**

---

**Prepared by:** Senior OCR Systems Engineer  
**Implementation Start:** TBD pending approval  
**Review Required:** Technical Lead, Product Owner
