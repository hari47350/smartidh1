# Windsurf IDE Implementation Prompt: OCR Engine Multi-Angle Processing & Format Optimization

## Context
You are implementing a phased OCR (Optical Character Recognition) upgrade to improve document extraction accuracy. Based on analysis of 32 test cases across 8 government ID documents, the system needs multi-angle processing, format optimization, and intelligent routing.

---

## Phase 0: Input Validation & Format Optimization (Week 1)

### Task 0.1: Create OCR Configuration System

**Location:** `src/ingestion/ocr_pipeline/config.py`

**Requirements:**
- Create a `OCRConfig` class using Pydantic with the following settings:
  - `min_dpi`: 150 (default)
  - `blur_threshold`: 100.0 (default)
  - `max_file_size_mb`: 10
  - `confidence_thresholds`: dictionary with keys 'id_card', 'driving_license', 'pan_card', 'passport' each mapping to confidence threshold values (35, 25, 20, 38 respectively)
  - `document_types`: list of supported document types
  - `enabled_phases`: list of enabled processing phases [0, 1, 2, 3]
  - `avoid_rotation_angles`: list of angles to skip (include 270 based on analysis)

- Make config loadable from `.env` file with `OCR_` prefix
- Create singleton instance accessible globally as `config`

**Expected Output:**
```python
# config.py should expose:
from ingestion.ocr_pipeline.config import config
print(config.confidence_thresholds['id_card'])  # Returns 35
```

---

### Task 0.2: Implement Image Quality Gate

**Location:** `src/ingestion/ocr_pipeline/quality_gate.py`

**Requirements:**
- Create `QualityGate` class with `assess(image_path: str) -> Dict` method
- Implement checks for:
  1. **DPI Estimation:** Estimate image DPI from dimensions; reject if < 150 DPI
  2. **Blur Detection:** Use Laplacian variance to detect blur; reject if < `blur_threshold`
  3. **Orientation Detection:** Use Hough lines to detect text line angles; return detected orientation (0, 90, 180, or 270)
  4. **File Size Validation:** Check against `max_file_size_mb`
  
- Return dictionary with:
  - `passed`: bool
  - `checks`: dict with individual check results
  - `recommendations`: list of strings with improvement suggestions
  - `detected_orientation`: int (0, 90, 180, 270)

**Key Analysis Data to Use:**
- Documents with <150 DPI should be flagged (currently ~30% of uploads)
- Blur threshold: Use Laplacian variance >100
- Orientation detection critical for documents currently at 270° (0% confidence cases)

**Testing:**
- Test with provided images (8 documents × 4 rotations)
- Create test cases in `tests/test_quality_gate.py`

---

### Task 0.3: Create File Format Converter

**Location:** `src/ingestion/ocr_pipeline/format_converter.py`

**Requirements:**
- Create `FormatConverter` class with `optimize(image_path: str) -> Tuple[str, str]` method
- Implement conversion:
  - JPG/JPEG → WebP (lossless, quality=95)
  - PNG → WebP (if >5MB)
  - Leave WebP unchanged
  - Return: (converted_path, conversion_status)

- Track conversion:
  - Original file size
  - Converted file size
  - Compression ratio achieved
  - Time taken

**Analysis Context:**
- WebP achieves 41.66% avg confidence vs. JPG's 26.89% (14.81pp improvement)
- Expected processing overhead: <200ms per document
- File size reduction: 20-40% typical

**Implementation Notes:**
```python
# Use PIL/Pillow for WebP conversion
from PIL import Image

img = Image.open(jpg_path)
img.save(webp_path, 'WEBP', quality=95)
```

---

### Task 0.4: Update Worker to Use Quality Gate & Format Converter

**Location:** `src/ingestion/worker.py`

**Modifications:**
```python
# Add at beginning of document processing pipeline:
from .ocr_pipeline.quality_gate import QualityGate
from .ocr_pipeline.format_converter import FormatConverter
from .ocr_pipeline.config import config

def process_document(file_path: str):
    # Step 1: Quality Gate
    quality_gate = QualityGate(config)
    quality_result = quality_gate.assess(file_path)
    
    if not quality_result['passed']:
        return {
            'status': 'REJECTED',
            'reason': 'Quality check failed',
            'recommendations': quality_result['recommendations']
        }
    
    # Step 2: Format Optimization
    converter = FormatConverter()
    optimized_path, conversion_status = converter.optimize(file_path)
    
    # Step 3: Log detected orientation for Phase 1
    detected_orientation = quality_result['detected_orientation']
    
    # Step 4: Continue with existing OCR processing
    # (updated in Phase 1 to use detected_orientation)
```

---

## Phase 1: Multi-Angle Processing (Week 2)

### Task 1.1: Create Universal OCR Engine

**Location:** `src/ingestion/ocr_pipeline/universal_ocr.py`

**Requirements:**
- Create `UniversalOCR` class with `extract(image_path: str) -> Dict` method
- Implement basic OCR using Tesseract/EasyOCR with:
  - Minimal preprocessing for speed
  - Word-level confidence scores
  - Bounding box information
  - Return structure:
    ```python
    {
        'text': 'extracted text',
        'confidence': 42.5,  # average confidence
        'words': [
            {
                'text': 'word',
                'confidence': 85,
                'bbox': (x1, y1, x2, y2)
            },
            ...
        ],
        'processing_time_ms': 1250
    }
    ```

**Performance Requirements:**
- <2 seconds for standard documents (based on analysis showing Phase 1 should handle 80% in <2s)
- Minimal memory footprint for batch processing

---

### Task 1.2: Implement Multi-Angle Processor

**Location:** `src/ingestion/ocr_pipeline/multi_angle_processor.py`

**Requirements:**
- Create `MultiAngleProcessor` class with:
  - `process_optimal_angle(image_path: str, document_type: str) -> Dict` method
  - Test angles based on document type:
    - ID cards, Passports: Try [0°, 180°] (data shows 75% optimal at 180°)
    - Driving licenses: Try [0°, 90°] (avoid 270° per analysis)
    - PAN cards: Try [0°, 180°] (NEVER 270° - 0% confidence failure)
    - Default: [0°, 180°]

- Implementation logic:
  ```python
  def process_optimal_angle(image_path, document_type):
      results = {}
      angles = self.get_angles_for_type(document_type)
      
      for angle in angles:
          rotated = rotate_image(image_path, angle)
          ocr_result = self.universal_ocr.extract(rotated)
          results[angle] = {
              'confidence': ocr_result['confidence'],
              'text': ocr_result['text'],
              'ocr_result': ocr_result
          }
      
      optimal_angle = max(results, key=lambda x: results[x]['confidence'])
      confidence_improvement = results[optimal_angle]['confidence'] - results[0]['confidence']
      
      return {
          'optimal_angle': optimal_angle,
          'ocr_result': results[optimal_angle]['ocr_result'],
          'confidence_improvement': confidence_improvement,
          'all_angles_tested': results
      }
  ```

- **Data Logging:** Track:
  - Document filename
  - Document type
  - Optimal angle found
  - Confidence improvement %
  - Processing time

**Analysis Context:**
- Expected gain: 15-20% accuracy improvement
- Document with 270° failure (PAN card): Now processes safely with [0°, 180°]
- Voter Card variance issue: Will detect and log as high-variance document

---

### Task 1.3: Create Angle Rotation Utility

**Location:** `src/ingestion/ocr_pipeline/image_utils.py`

**Requirements:**
- `rotate_image(image_path: str, angle: int) -> np.ndarray` - rotate using OpenCV
- `get_image_dimensions(image_path: str) -> Tuple[int, int]` - width, height
- `calculate_aspect_ratio(image_path: str) -> float` - width/height
- `detect_document_bounds(image_path: str) -> Tuple` - find document corners using Canny edge detection
- Handle rotations that change aspect ratio correctly

---

### Task 1.4: Update Worker for Phase 1

**Location:** `src/ingestion/worker.py` (Phase 1 update)

**Modifications:**
```python
# Replace existing OCR call with:
from .ocr_pipeline.multi_angle_processor import MultiAngleProcessor

def process_document(file_path: str, detected_orientation: int):
    # ... quality gate and format conversion from Phase 0 ...
    
    # Phase 1: Multi-Angle Processing
    document_type = classify_document(file_path)  # Use existing classifier
    
    processor = MultiAngleProcessor(config, universal_ocr)
    result = processor.process_optimal_angle(file_path, document_type)
    
    # Log analytics
    log_angle_selection({
        'filename': Path(file_path).name,
        'detected_by_qg': detected_orientation,
        'selected_optimal': result['optimal_angle'],
        'improvement': result['confidence_improvement'],
        'confidence': result['ocr_result']['confidence']
    })
    
    # Continue with field extraction using result['ocr_result']
```

---

### Task 1.5: Create Comprehensive Tests

**Location:** `tests/test_multi_angle_processing.py`

**Test Cases:**
1. **Aadhar at 180°:** Should achieve 57% confidence (highest in dataset)
2. **Voter Card multi-angle:** Should detect 90° as better than 0°
3. **Driving License 270° safety:** Should skip 270°, test 0° and 180° only
4. **PAN Card protection:** Should NEVER process at 270°, should avoid catastrophic 0% failure
5. **WhatsApp Image 2 (PAN):** Should handle the 37-point variance case gracefully

---

## Phase 2: Document Classification & Routing (Week 3)

### Task 2.1: Implement Document Type Classifier

**Location:** `src/ingestion/ocr_pipeline/document_classifier.py`

**Requirements:**
- Create `DocumentClassifier` class
- Classify documents into: `['id_card', 'passport', 'driving_license', 'pan_card', 'election_card', 'university_id']`
- Use existing model or implement based on visual features:
  - Tesseract layout analysis
  - Template matching
  - Text patterns (e.g., "AADHAAR" for Aadhar)

- Return:
  ```python
  {
      'document_type': 'id_card',
      'confidence': 0.95,
      'alternative_types': [('passport', 0.05)]
  }
  ```

**Analysis Context:**
- ID cards: 39.33% avg confidence
- Passports: 37.47% avg confidence
- Driving licenses: 25.87% avg confidence (lowest - needs special handling)
- PAN cards: 23.92% avg confidence (critical failure at 270°)

---

### Task 2.2: Create Routing Engine

**Location:** `src/ingestion/ocr_pipeline/routing_engine.py`

**Requirements:**
- Create `RoutingEngine` class with routing logic based on:
  - Document type
  - Confidence score
  - Confidence variance across angles
  - Quality gate signals

- Routing decisions:
  ```python
  ROUTING_RULES = {
      'id_card': {
          'auto_approve_threshold': 40,
          'manual_review_threshold': 25,
          'preprocessing': 'standard',
          'multi_angle': False
      },
      'passport': {
          'auto_approve_threshold': 38,
          'manual_review_threshold': 25,
          'preprocessing': 'standard',
          'multi_angle': False
      },
      'driving_license': {
          'auto_approve_threshold': 35,
          'manual_review_threshold': 20,
          'preprocessing': 'enhanced',
          'multi_angle': True  # Mandatory
      },
      'pan_card': {
          'auto_approve_threshold': 30,
          'manual_review_threshold': 15,
          'preprocessing': 'maximal',
          'multi_angle': True,  # Mandatory
          'avoid_angles': [270]  # CRITICAL
      }
  }
  ```

**Implementation:**
```python
def route_document(self, confidence, document_type, confidence_range):
    rules = ROUTING_RULES.get(document_type)
    
    if confidence >= rules['auto_approve_threshold']:
        return {
            'route': 'AUTO_APPROVE',
            'confidence': confidence,
            'risk_level': 'LOW'
        }
    elif confidence >= rules['manual_review_threshold']:
        if confidence_range > 15:
            return {
                'route': 'MANUAL_REVIEW',
                'reason': 'High confidence variance',
                'risk_level': 'MEDIUM'
            }
        else:
            return {
                'route': 'CONDITIONAL_APPROVE',
                'risk_level': 'LOW'
            }
    else:
        return {
            'route': 'ESCALATE_MANUAL',
            'risk_level': 'HIGH'
        }
```

---

### Task 2.3: Update Worker for Phase 2

**Location:** `src/ingestion/worker.py` (Phase 2 update)

**Modifications:**
```python
# Add document classification and routing:
from .ocr_pipeline.document_classifier import DocumentClassifier
from .ocr_pipeline.routing_engine import RoutingEngine

def process_document(file_path: str):
    # ... Phases 0-1 ...
    
    # Phase 2: Classification & Routing
    classifier = DocumentClassifier(config)
    doc_type = classifier.classify(file_path)
    
    router = RoutingEngine()
    routing_decision = router.route_document(
        confidence=result['ocr_result']['confidence'],
        document_type=doc_type['document_type'],
        confidence_range=calculate_confidence_range(result['all_angles_tested'])
    )
    
    # Route based on decision
    if routing_decision['route'] == 'AUTO_APPROVE':
        return {'status': 'APPROVED', 'confidence': result['ocr_result']['confidence']}
    elif routing_decision['route'] == 'MANUAL_REVIEW':
        return {'status': 'REVIEW_REQUIRED', 'reason': routing_decision.get('reason')}
    # ... handle other routes
```

---

## Phase 3: Confidence-Based Escalation (Week 4)

### Task 3.1: Create Escalation Handler

**Location:** `src/ingestion/ocr_pipeline/escalation_handler.py`

**Requirements:**
- Create `EscalationHandler` class
- Implement escalation logic:
  ```python
  IF confidence < 20% THEN
      route = 'AUTO_REJECT'
      action = 'SCHEDULE_REPROCESSING'
  ELIF 20% ≤ confidence < 30% THEN
      route = 'MANUAL_REVIEW'
      priority = 'HIGH'
  ELIF 30% ≤ confidence < 40% THEN
      route = 'CONDITIONAL_ROUTE'  # depends on doc type
  ELIF confidence ≥ 40% THEN
      route = 'AUTO_APPROVE'
      store_confidence = True
  
  IF confidence_range > 15% THEN
      flag_layout_issue = True
      recommend_preprocessing = True
  ```

- Return escalation decision with:
  - Route destination
  - Priority level
  - Recommended actions
  - Flags for analytics

---

### Task 3.2: Create Monitoring & Analytics

**Location:** `src/ingestion/ocr_pipeline/analytics.py`

**Requirements:**
- Create `OcrAnalytics` class to track:
  1. **Rotation Optimization Rate:** % of documents with >5% confidence gain
  2. **Confidence Distribution:** Histogram of scores
  3. **Multi-Angle Benefits:** Avg gain from secondary angle
  4. **Format Conversion Impact:** JPG→WebP confidence improvement
  5. **Escalation Metrics:** Manual review rate, auto-approval rate, rejection rate

- Implement metrics collection:
  ```python
  def log_processing(self, metrics: Dict):
      # Store to database or file for analysis
      # Track:
      # - timestamp
      # - document_type
      # - optimal_angle
      # - confidence
      # - routing_decision
      # - processing_time
  ```

- Create dashboard query methods:
  - `get_confidence_distribution(time_range)`
  - `get_document_type_performance()`
  - `get_angle_optimization_rate()`
  - `get_manual_review_trend()`

---

### Task 3.3: Update Worker Final Integration

**Location:** `src/ingestion/worker.py` (Final integration)

**Complete workflow:**
```python
def process_document(file_path: str):
    # Phase 0: Quality Gate & Format Optimization
    quality_gate = QualityGate(config)
    quality_result = quality_gate.assess(file_path)
    
    if not quality_result['passed']:
        return {'status': 'REJECTED', 'reason': 'Quality check failed'}
    
    optimized_path, _ = FormatConverter().optimize(file_path)
    
    # Phase 1: Multi-Angle Processing
    classifier = DocumentClassifier(config)
    document_type = classifier.classify(optimized_path)
    
    processor = MultiAngleProcessor(config, universal_ocr)
    angle_result = processor.process_optimal_angle(
        optimized_path,
        document_type['document_type']
    )
    
    # Phase 2: Routing Decision
    router = RoutingEngine()
    routing = router.route_document(
        angle_result['ocr_result']['confidence'],
        document_type['document_type'],
        calculate_confidence_range(angle_result['all_angles_tested'])
    )
    
    # Phase 3: Escalation
    escalator = EscalationHandler()
    final_decision = escalator.escalate(
        routing,
        angle_result['ocr_result']['confidence'],
        calculate_variance(angle_result['all_angles_tested'])
    )
    
    # Analytics
    analytics = OcrAnalytics()
    analytics.log_processing({
        'filename': Path(file_path).name,
        'document_type': document_type['document_type'],
        'optimal_angle': angle_result['optimal_angle'],
        'confidence': angle_result['ocr_result']['confidence'],
        'routing_decision': final_decision['route'],
        'processing_time': calculate_total_time()
    })
    
    return final_decision
```

---

## Code Organization Structure

```
src/ingestion/ocr_pipeline/
├── __init__.py
├── config.py                           # Task 0.1
├── quality_gate.py                     # Task 0.2
├── format_converter.py                 # Task 0.3
├── image_utils.py                      # Task 1.3
├── universal_ocr.py                    # Task 1.1
├── multi_angle_processor.py            # Task 1.2
├── document_classifier.py              # Task 2.1
├── routing_engine.py                   # Task 2.2
├── escalation_handler.py               # Task 3.1
├── analytics.py                        # Task 3.2
└── pipeline.py                         # Main orchestrator

tests/
├── test_quality_gate.py                # Task 0.2
├── test_format_converter.py            # Task 0.3
├── test_multi_angle_processing.py      # Task 1.5
├── test_document_classifier.py         # Task 2.1
├── test_routing_engine.py              # Task 2.2
└── test_escalation_handler.py          # Task 3.1

src/ingestion/
└── worker.py                           # Modified in Tasks 0.4, 1.4, 2.3, 3.3
```

---

## Testing Data

Use the 8 provided test documents (32 instances across 4 rotations):
- Aadhar (WebP): Best at 180° (57% confidence)
- Voter Card (JPEG): Anomaly - best at 90° (43%)
- Driving License (JPG): Poor across angles, worst at 270° (4%)
- Phase1 Input (JPEG): Best at 180° (46.60%)
- WhatsApp Image 1 (JPG): Low variance, best at 0° (34%)
- OIP Passport (WebP): Best at 180° (44.37%)
- Download-3 (JPG): Best at 180° (41%)
- WhatsApp Image 2 (JPEG): **CRITICAL - 0% at 270°**, best at 0° (37%)

---

## Success Criteria

**Phase 0 Complete:**
- ✅ Quality gate rejects <150 DPI images
- ✅ Format converter achieves 14.81% confidence improvement
- ✅ Processing time increase <200ms

**Phase 1 Complete:**
- ✅ Multi-angle processing adds 15-20% accuracy
- ✅ Processing time increase <500ms
- ✅ Voter Card detects 90° as optimal
- ✅ PAN card never processes at 270°

**Phase 2 Complete:**
- ✅ Document classification accuracy >95%
- ✅ Routing decisions match expected thresholds
- ✅ ID cards (avg 40%+) route to auto-approval
- ✅ Driving licenses (avg 26%) route to manual review

**Phase 3 Complete:**
- ✅ Manual review rate reduced from 43.75% to <20%
- ✅ Auto-approval rate >60%
- ✅ Analytics dashboard shows all KPIs
- ✅ Confidence distribution shifts right (higher scores)

---

## Dependencies

```
requirements.txt additions:
Pillow>=9.0.0          # WebP conversion
opencv-python>=4.5.0   # Image processing
pytesseract>=0.3.10    # OCR (or EasyOCR)
numpy>=1.21.0          # Array operations
pydantic>=2.0.0        # Configuration
python-dotenv>=0.19.0  # Environment loading
```

---

## Implementation Notes

1. **Order Matters:** Implement in Phase order (0→1→2→3) for incremental testing
2. **Feature Flags:** Wrap new phases with feature flags for safe rollout
3. **Backward Compatibility:** Keep existing OCR call working during Phase 0-1
4. **Data Logging:** Log all metrics for post-implementation analysis
5. **Error Handling:** Graceful fallback if multi-angle processing fails
6. **Performance:** Monitor processing time at each phase

---

**Prompt Last Updated:** January 31, 2026
**Expected Timeline:** 4 weeks (1 week per phase)
**Estimated LOC:** 2,500-3,000 lines (including tests)
