"""
OCR Pipeline Metrics Collection

Collects and aggregates metrics for monitoring the OCR pipeline performance.
Tracks phase hit rates, processing times, confidence scores, and error patterns.
"""

import time
import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


@dataclass
class ProcessingMetric:
    """Single processing event metric"""
    timestamp: float
    document_type: Optional[str]
    phase_used: Optional[int]
    confidence: Optional[float]
    processing_time: float
    status: str  # 'completed', 'failed', 'rejected'
    quality_score: Optional[float] = None
    error_type: Optional[str] = None
    file_size: Optional[int] = None


@dataclass
class AggregatedMetrics:
    """Aggregated metrics for reporting"""
    total_processed: int = 0
    success_rate: float = 0.0
    average_confidence: float = 0.0
    average_processing_time: float = 0.0
    phase_hit_rates: Dict[int, float] = field(default_factory=dict)
    document_type_stats: Dict[str, Dict] = field(default_factory=dict)
    error_rates: Dict[str, float] = field(default_factory=dict)
    quality_distribution: Dict[str, float] = field(default_factory=dict)
    time_distribution: Dict[str, float] = field(default_factory=dict)


class MetricsCollector:
    """Collects and aggregates OCR pipeline metrics"""
    
    def __init__(self, max_history: int = 10000):
        self.max_history = max_history
        self.metrics: deque = deque(maxlen=max_history)
        self.lock = threading.Lock()
        
        # Aggregated metrics cache
        self._aggregated_cache: Optional[AggregatedMetrics] = None
        self._cache_timestamp = 0
        self._cache_ttl = 60  # Cache for 60 seconds
        
    def record_processing(self, metric: ProcessingMetric) -> None:
        """Record a processing event"""
        with self.lock:
            self.metrics.append(metric)
            self._invalidate_cache()
        
        # Log significant events
        if metric.status == "failed":
            logger.warning(f"Processing failed: {metric.error_type}")
        elif metric.confidence and metric.confidence < 50:
            logger.info(f"Low confidence extraction: {metric.confidence:.1f}")
    
    def record_phase_transition(self, from_phase: int, to_phase: int, reason: str) -> None:
        """Record phase transition for analysis"""
        logger.info(f"Phase transition: {from_phase} → {to_phase} ({reason})")
    
    def get_aggregated_metrics(self, time_window: Optional[int] = None) -> AggregatedMetrics:
        """
        Get aggregated metrics
        
        Args:
            time_window: Optional time window in seconds (default: all metrics)
        """
        with self.lock:
            # Check cache
            if (self._aggregated_cache and 
                time.time() - self._cache_timestamp < self._cache_ttl and
                time_window is None):
                return self._aggregated_cache
            
            # Filter metrics by time window if specified
            if time_window:
                cutoff_time = time.time() - time_window
                relevant_metrics = [m for m in self.metrics if m.timestamp >= cutoff_time]
            else:
                relevant_metrics = list(self.metrics)
            
            if not relevant_metrics:
                return AggregatedMetrics()
            
            # Calculate aggregates
            aggregated = AggregatedMetrics()
            aggregated.total_processed = len(relevant_metrics)
            
            # Success rate
            successful = sum(1 for m in relevant_metrics if m.status == "completed")
            aggregated.success_rate = (successful / len(relevant_metrics)) * 100
            
            # Confidence and processing time
            confidences = [m.confidence for m in relevant_metrics if m.confidence is not None]
            if confidences:
                aggregated.average_confidence = sum(confidences) / len(confidences)
            
            times = [m.processing_time for m in relevant_metrics]
            aggregated.average_processing_time = sum(times) / len(times)
            
            # Phase hit rates
            phase_counts = defaultdict(int)
            for m in relevant_metrics:
                if m.phase_used is not None:
                    phase_counts[m.phase_used] += 1
            
            if phase_counts:
                total = sum(phase_counts.values())
                aggregated.phase_hit_rates = {
                    phase: (count / total) * 100 
                    for phase, count in phase_counts.items()
                }
            
            # Document type statistics
            doc_stats = defaultdict(lambda: {"count": 0, "avg_confidence": 0, "avg_time": 0})
            for m in relevant_metrics:
                if m.document_type:
                    stats = doc_stats[m.document_type]
                    stats["count"] += 1
                    if m.confidence:
                        stats["avg_confidence"] += m.confidence
                    stats["avg_time"] += m.processing_time
            
            for doc_type, stats in doc_stats.items():
                if stats["count"] > 0:
                    stats["avg_confidence"] /= stats["count"]
                    stats["avg_time"] /= stats["count"]
                    aggregated.document_type_stats[doc_type] = dict(stats)
            
            # Error rates
            error_counts = defaultdict(int)
            for m in relevant_metrics:
                if m.status == "failed" and m.error_type:
                    error_counts[m.error_type] += 1
            
            if error_counts:
                total_errors = sum(error_counts.values())
                aggregated.error_rates = {
                    error_type: (count / total_errors) * 100
                    for error_type, count in error_counts.items()
                }
            
            # Quality distribution
            quality_scores = [m.quality_score for m in relevant_metrics if m.quality_score is not None]
            if quality_scores:
                aggregated.quality_distribution = {
                    "excellent": sum(1 for q in quality_scores if q >= 90),
                    "good": sum(1 for q in quality_scores if 70 <= q < 90),
                    "fair": sum(1 for q in quality_scores if 50 <= q < 70),
                    "poor": sum(1 for q in quality_scores if q < 50)
                }
            
            # Time distribution
            aggregated.time_distribution = {
                "fast": sum(1 for t in times if t < 2),
                "medium": sum(1 for t in times if 2 <= t < 5),
                "slow": sum(1 for t in times if 5 <= t < 10),
                "very_slow": sum(1 for t in times if t >= 10)
            }
            
            # Update cache
            if time_window is None:
                self._aggregated_cache = aggregated
                self._cache_timestamp = time.time()
            
            return aggregated
    
    def get_phase_efficiency(self, phase: int) -> Dict[str, float]:
        """Get efficiency metrics for a specific phase"""
        with self.lock:
            phase_metrics = [m for m in self.metrics if m.phase_used == phase]
            
            if not phase_metrics:
                return {}
            
            return {
                "count": len(phase_metrics),
                "success_rate": sum(1 for m in phase_metrics if m.status == "completed") / len(phase_metrics) * 100,
                "avg_confidence": sum(m.confidence for m in phase_metrics if m.confidence) / len(phase_metrics) if any(m.confidence for m in phase_metrics) else 0,
                "avg_time": sum(m.processing_time for m in phase_metrics) / len(phase_metrics)
            }
    
    def get_hourly_stats(self, hours: int = 24) -> Dict[str, Any]:
        """Get hourly processing statistics"""
        with self.lock:
            cutoff = time.time() - (hours * 3600)
            recent_metrics = [m for m in self.metrics if m.timestamp >= cutoff]
            
            # Group by hour
            hourly_counts = defaultdict(int)
            hourly_success = defaultdict(int)
            
            for m in recent_metrics:
                hour = datetime.fromtimestamp(m.timestamp).hour
                hourly_counts[hour] += 1
                if m.status == "completed":
                    hourly_success[hour] += 1
            
            return {
                "hours": list(range(24)),
                "counts": [hourly_counts[h] for h in range(24)],
                "success_rates": [
                    (hourly_success[h] / hourly_counts[h] * 100) if hourly_counts[h] > 0 else 0
                    for h in range(24)
                ]
            }
    
    def _invalidate_cache(self):
        """Invalidate the aggregated metrics cache"""
        self._aggregated_cache = None
        self._cache_timestamp = 0
    
    def export_metrics(self, format: str = "json") -> str:
        """Export metrics in specified format"""
        aggregated = self.get_aggregated_metrics()
        
        if format == "json":
            import json
            return json.dumps({
                "timestamp": datetime.now().isoformat(),
                "metrics": aggregated.__dict__
            }, indent=2)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def reset_metrics(self) -> None:
        """Reset all collected metrics"""
        with self.lock:
            self.metrics.clear()
            self._invalidate_cache()
            logger.info("Metrics reset")


# Global metrics collector instance
metrics_collector = MetricsCollector()
