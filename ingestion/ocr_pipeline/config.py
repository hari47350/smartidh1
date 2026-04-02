"""
OCR Pipeline Configuration System

Handles loading and validation of OCR pipeline configuration from
YAML files and environment variables.
"""

import os
import yaml
from typing import List, Dict, Any
try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings
from pydantic import Field
from pathlib import Path


class OCRConfig(BaseSettings):
    """Configuration for OCR Pipeline using Pydantic for validation"""
    
    # Feature flags
    enabled: bool = Field(default=True, env="OCR_ENABLED")
    feature_flag: bool = Field(default=True, env="ENABLE_PHASED_PIPELINE")
    log_level: str = Field(default="INFO", env="OCR_LOG_LEVEL")
    
    # Quality Gate Settings
    min_dpi: int = Field(default=150, env="OCR_MIN_DPI")
    max_file_size_mb: int = Field(default=10, env="OCR_MAX_FILE_SIZE_MB")
    blur_threshold: float = Field(default=100.0, env="OCR_BLUR_THRESHOLD")
    supported_formats: List[str] = Field(
        default=['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.pdf'],
        env="OCR_SUPPORTED_FORMATS"
    )
    
    # Phase Configuration
    enabled_phases: List[int] = Field(default=[0, 1, 2, 3], env="OCR_ENABLED_PHASES")
    
    # Phase 1 - Universal OCR
    phase_1_timeout: float = Field(default=2.0, env="OCR_PHASE_1_TIMEOUT")
    phase_1_confidence_threshold: int = Field(default=70, env="OCR_PHASE_1_CONFIDENCE")
    phase_1_psm_mode: int = Field(default=6, env="OCR_PHASE_1_PSM")
    
    # Phase 2 - Document-Aware OCR
    phase_2_timeout: float = Field(default=5.0, env="OCR_PHASE_2_TIMEOUT")
    phase_2_confidence_threshold: int = Field(default=60, env="OCR_PHASE_2_CONFIDENCE")
    phase_2_document_specific_psm: bool = Field(default=True, env="OCR_PHASE_2_SPECIFIC_PSM")
    phase_2_roi_detection: bool = Field(default=True, env="OCR_PHASE_2_ROI_DETECTION")
    
    # Phase 3 - Aggressive Preprocessing
    phase_3_timeout: float = Field(default=10.0, env="OCR_PHASE_3_TIMEOUT")
    phase_3_confidence_threshold: int = Field(default=50, env="OCR_PHASE_3_CONFIDENCE")
    phase_3_methods: List[str] = Field(
        default=["adaptive_threshold", "morphological_operations", "noise_removal"],
        env="OCR_PHASE_3_METHODS"
    )
    
    # Performance Settings
    max_concurrent_documents: int = Field(default=10, env="OCR_MAX_CONCURRENT")
    queue_size: int = Field(default=100, env="OCR_QUEUE_SIZE")
    cache_preprocessed_images: bool = Field(default=True, env="OCR_CACHE_IMAGES")
    cache_ttl_seconds: int = Field(default=3600, env="OCR_CACHE_TTL")
    
    # Monitoring
    monitoring_enabled: bool = Field(default=True, env="OCR_MONITORING_ENABLED")
    metrics_endpoint: str = Field(default="/metrics", env="OCR_METRICS_ENDPOINT")
    log_phase_transitions: bool = Field(default=True, env="OCR_LOG_PHASES")
    track_processing_times: bool = Field(default=True, env="OCR_TRACK_TIMES")
    alert_error_rate: float = Field(default=0.05, env="OCR_ALERT_ERROR_RATE")
    
    # Error Handling
    max_retries: int = Field(default=3, env="OCR_MAX_RETRIES")
    retry_delay_seconds: float = Field(default=1.0, env="OCR_RETRY_DELAY")
    fallback_to_next_phase: bool = Field(default=True, env="OCR_FALLBACK_PHASE")
    save_failed_images: bool = Field(default=True, env="OCR_SAVE_FAILED")
    failed_image_path: str = Field(default="./failed_ocr_images/", env="OCR_FAILED_PATH")
    
    # Orientation Detection
    enable_orientation_detection: bool = Field(default=True, env="OCR_ENABLE_ORIENTATION")
    orientation_confidence_threshold: float = Field(default=60.0, env="OCR_ORIENTATION_CONFIDENCE")
    image_dump_dir: str = Field(default="./image_dumps/", env="OCR_IMAGE_DUMP_DIR")
    
    # Layout Contract
    layout_contract_enabled: bool = Field(default=False, env="OCR_LAYOUT_CONTRACT_ENABLED")
    layout_contract_aspect_ratio_tolerance: float = Field(default=0.05, env="OCR_LAYOUT_ASPECT_TOLERANCE")
    layout_contract_require_horizontal: bool = Field(default=True, env="OCR_LAYOUT_REQUIRE_HORIZONTAL")
    layout_contract_mask_photo: bool = Field(default=True, env="OCR_LAYOUT_MASK_PHOTO")
    
    # Windsurf OCR Improvements (FOR TESTING ONLY)
    # Document-specific confidence thresholds
    confidence_thresholds: Dict[str, int] = Field(
        default={
            'id_card': 35,
            'driving_license': 25,
            'pan_card': 20,
            'passport': 38,
            'election_card': 30,
            'university_id': 30
        },
        env="OCR_CONFIDENCE_THRESHOLDS"
    )
    
    # Angles to avoid during multi-angle processing (270° causes failures)
    avoid_rotation_angles: List[int] = Field(default=[270], env="OCR_AVOID_ROTATION_ANGLES")
    
    # Document-specific angle preferences
    document_angle_preferences: Dict[str, List[int]] = Field(
        default={
            'id_card': [0, 180],
            'passport': [0, 180],
            'driving_license': [0, 90],
            'pan_card': [0, 180],
            'election_card': [0, 90, 180],
            'default': [0, 180]
        },
        env="OCR_DOCUMENT_ANGLE_PREFERENCES"
    )
    
    # Multi-angle processing settings
    enable_multi_angle: bool = Field(default=True, env="OCR_ENABLE_MULTI_ANGLE")
    multi_angle_max_time: float = Field(default=10.0, env="OCR_MULTI_ANGLE_MAX_TIME")
    
    # Format optimization settings
    enable_format_optimization: bool = Field(default=True, env="OCR_ENABLE_FORMAT_OPTIMIZATION")
    target_format: str = Field(default="webp", env="OCR_TARGET_FORMAT")
    webp_quality: int = Field(default=95, env="OCR_WEBP_QUALITY")
    
    # Development
    debug_mode: bool = Field(default=False, env="OCR_DEBUG_MODE")
    save_intermediate_results: bool = Field(default=False, env="OCR_SAVE_INTERMEDIATE")
    intermediate_results_path: str = Field(default="./debug_images/", env="OCR_DEBUG_PATH")
    mock_ocr_for_testing: bool = Field(default=False, env="OCR_MOCK_OCR")
    
    class Config:
        env_file = ".env"
        env_prefix = "OCR_"
        case_sensitive = False
        extra = "allow"
        
    @classmethod
    def load_from_yaml(cls, config_path: str = None) -> "OCRConfig":
        """Load configuration from YAML file with environment override"""
        if config_path is None:
            # Default config location
            config_path = os.path.join(os.path.dirname(__file__), "../../../ocr_config.yaml")
        
        config_file = Path(config_path)
        
        if config_file.exists():
            with open(config_file, 'r') as f:
                yaml_config = yaml.safe_load(f)
            
            # Flatten nested YAML for environment compatibility
            flat_config = cls._flatten_config(yaml_config)
            
            # Create instance with YAML values
            return cls(**flat_config)
        else:
            # Use defaults if no config file
            return cls()
    
    @staticmethod
    def _flatten_config(config: Dict[str, Any], parent_key: str = '', sep: str = '_') -> Dict[str, Any]:
        """Flatten nested dictionary for Pydantic compatibility"""
        items = []
        for k, v in config.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(OCRConfig._flatten_config(v, new_key, sep=sep).items())
            elif isinstance(v, list):
                # Convert lists to comma-separated strings for env vars
                items.append((new_key, ','.join(map(str, v)) if v else []))
            else:
                items.append((new_key, v))
        return dict(items)
    
    def get_phase_config(self, phase: int) -> Dict[str, Any]:
        """Get configuration for specific phase"""
        return {
            "timeout": getattr(self, f"phase_{phase}_timeout", 5.0),
            "confidence_threshold": getattr(self, f"phase_{phase}_confidence_threshold", 70),
            "enabled": phase in self.enabled_phases
        }
    
    def is_phase_enabled(self, phase: int) -> bool:
        """Check if a phase is enabled"""
        return phase in self.enabled_phases


# Global configuration instance
config = OCRConfig.load_from_yaml()
