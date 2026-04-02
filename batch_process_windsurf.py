#!/usr/bin/env python3
"""
Batch process images with Windsurf OCR improvements
FOR TESTING PURPOSE ONLY - Demonstrates multi-angle processing with document-specific angles
"""

import os
import sys
import cv2
import numpy as np
import requests
from pathlib import Path
from datetime import datetime
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ingestion.ocr_pipeline.config import config
from ingestion.ocr_pipeline.multi_angle_processor import MultiAngleProcessor


class SimpleUniversalOCR:
    """Simple OCR wrapper for testing"""
    
    def __init__(self, api_url):
        self.api_url = api_url
    
    def extract(self, image_path):
        """Extract text using API"""
        try:
            with open(image_path, 'rb') as f:
                files = {'file': (os.path.basename(image_path), f, 'image/jpeg')}
                response = requests.post(self.api_url, files=files, timeout=60)
            
            if response.status_code == 200:
                result = response.json()
                return {
                    'text': result.get('extracted_text', ''),
                    'confidence': result.get('ocr_confidence', 0),
                    'document_type': result.get('document_type', 'general'),
                    'full_result': result
                }
            else:
                return {
                    'text': '',
                    'confidence': 0,
                    'error': f"HTTP {response.status_code}"
                }
        except Exception as e:
            return {
                'text': '',
                'confidence': 0,
                'error': str(e)
            }


def classify_document_simple(filename):
    """Simple document classification based on filename and content"""
    filename_lower = filename.lower()
    
    if 'aadhaar' in filename_lower or 'aadhar' in filename_lower:
        return 'id_card'
    elif 'voter' in filename_lower or 'election' in filename_lower:
        return 'election_card'
    elif 'pan' in filename_lower:
        return 'pan_card'
    elif 'passport' in filename_lower or 'oip' in filename_lower:
        return 'passport'
    elif 'driving' in filename_lower or 'license' in filename_lower or 'download' in filename_lower:
        return 'driving_license'
    elif 'phase1' in filename_lower:
        return 'id_card'  # Assume ID card
    else:
        return 'id_card'  # Default


def format_windsurf_result(image_file, result):
    """Format result with Windsurf improvements"""
    lines = []
    lines.append("=" * 80)
    lines.append(f"WINDSURF OCR PROCESSING RESULTS")
    lines.append(f"Image: {image_file.name}")
    lines.append(f"Processed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 80)
    lines.append("")
    
    # Document Classification
    lines.append("DOCUMENT CLASSIFICATION:")
    lines.append(f"  Type: {result['document_type']}")
    lines.append(f"  Confidence Threshold: {config.confidence_thresholds.get(result['document_type'], 30)}%")
    lines.append("")
    
    # Multi-Angle Processing Summary
    lines.append("MULTI-ANGLE PROCESSING:")
    lines.append(f"  Optimal Angle: {result['optimal_angle']}°")
    lines.append(f"  Confidence Improvement: {result['confidence_improvement']:+.2f}%")
    lines.append(f"  Processing Time: {result['processing_time']:.2f}s")
    lines.append(f"  Angles Tested: {list(result['all_angles_tested'].keys())}")
    lines.append("")
    
    # Results by Angle
    lines.append("RESULTS BY ANGLE:")
    lines.append("-" * 80)
    for angle, angle_result in sorted(result['all_angles_tested'].items()):
        confidence = angle_result['confidence']
        is_optimal = "✓ OPTIMAL" if angle == result['optimal_angle'] else ""
        is_avoided = "⚠ AVOIDED" if angle in config.avoid_rotation_angles else ""
        
        lines.append(f"  {angle}°: {confidence:.2f}% confidence {is_optimal} {is_avoided}")
        
        # Show extracted text preview (first 100 chars)
        text_preview = angle_result['text'][:100].replace('\n', ' ')
        if len(angle_result['text']) > 100:
            text_preview += "..."
        lines.append(f"      Text: {text_preview}")
        lines.append("")
    lines.append("-" * 80)
    lines.append("")
    
    # Statistics
    stats = result.get('statistics', {})
    if stats:
        lines.append("STATISTICS:")
        lines.append(f"  Mean Confidence: {stats.get('mean_confidence', 0):.2f}%")
        lines.append(f"  Std Deviation: {stats.get('std_confidence', 0):.2f}%")
        lines.append(f"  Confidence Range: {stats.get('confidence_range', 0):.2f}%")
        lines.append(f"  Min Confidence: {stats.get('min_confidence', 0):.2f}%")
        lines.append(f"  Max Confidence: {stats.get('max_confidence', 0):.2f}%")
        lines.append("")
    
    # Optimal Result Details
    optimal_result = result['ocr_result']
    lines.append("OPTIMAL ANGLE DETAILS:")
    lines.append(f"  Angle: {result['optimal_angle']}°")
    lines.append(f"  Confidence: {optimal_result.get('confidence', 0):.2f}%")
    lines.append(f"  Document Type: {optimal_result.get('document_type', 'N/A')}")
    lines.append("")
    
    # Full Extracted Text
    lines.append("EXTRACTED TEXT (OPTIMAL ANGLE):")
    lines.append("-" * 80)
    lines.append(optimal_result.get('text', '(No text extracted)'))
    lines.append("-" * 80)
    lines.append("")
    
    # Recommendations
    lines.append("RECOMMENDATIONS:")
    if result['confidence_improvement'] > 10:
        lines.append(f"  ✓ Multi-angle processing provided significant improvement (+{result['confidence_improvement']:.1f}%)")
    elif result['confidence_improvement'] > 0:
        lines.append(f"  ✓ Multi-angle processing provided minor improvement (+{result['confidence_improvement']:.1f}%)")
    else:
        lines.append(f"  ℹ Original orientation was optimal (no improvement needed)")
    
    if stats.get('confidence_range', 0) > 15:
        lines.append(f"  ⚠ High confidence variance ({stats['confidence_range']:.1f}%) - document may have layout issues")
    
    if result['optimal_angle'] == 180:
        lines.append(f"  ℹ Document was upside down - consider image capture improvements")
    
    lines.append("")
    
    return "\n".join(lines)


def process_all_images_windsurf(input_folder, output_folder, api_url):
    """Process all images using Windsurf multi-angle approach"""
    input_path = Path(input_folder)
    output_path = Path(output_folder)
    output_path.mkdir(exist_ok=True)
    
    # Get all image files
    image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.bmp']
    image_files = [f for f in input_path.iterdir() 
                   if f.suffix.lower() in image_extensions]
    
    print(f"Found {len(image_files)} images to process")
    print(f"Output folder: {output_path}")
    print(f"Multi-angle enabled: {config.enable_multi_angle}")
    print(f"Avoided angles: {config.avoid_rotation_angles}")
    print("=" * 80)
    
    # Initialize OCR and processor
    universal_ocr = SimpleUniversalOCR(api_url)
    processor = MultiAngleProcessor(config, universal_ocr)
    
    all_results = []
    
    for idx, image_file in enumerate(image_files, 1):
        print(f"\n[{idx}/{len(image_files)}] Processing: {image_file.name}")
        
        try:
            # Classify document
            document_type = classify_document_simple(image_file.name)
            print(f"  Classified as: {document_type}")
            
            # Process with multi-angle
            result = processor.process_optimal_angle(str(image_file), document_type)
            
            # Add statistics
            result['statistics'] = processor.get_statistics(result['all_angles_tested'])
            
            # Format and save results
            output_file = output_path / f"{image_file.stem}_windsurf_results.txt"
            result_text = format_windsurf_result(image_file, result)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(result_text)
            
            all_results.append({
                'filename': image_file.name,
                'document_type': document_type,
                'optimal_angle': result['optimal_angle'],
                'confidence': result['ocr_result'].get('confidence', 0),
                'improvement': result['confidence_improvement'],
                'confidence_range': result['statistics']['confidence_range']
            })
            
            print(f"  ✓ Optimal: {result['optimal_angle']}° "
                  f"(confidence: {result['ocr_result'].get('confidence', 0):.1f}%, "
                  f"improvement: {result['confidence_improvement']:+.1f}%)")
            print(f"  Results saved to: {output_file.name}")
            
        except Exception as e:
            print(f"  ✗ Error: {str(e)}")
            import traceback
            traceback.print_exc()
    
    # Create summary report
    summary_file = output_path / "windsurf_summary.txt"
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("WINDSURF OCR BATCH PROCESSING SUMMARY\n")
        f.write(f"Processed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 80 + "\n\n")
        
        f.write(f"Total Images: {len(all_results)}\n\n")
        
        f.write("RESULTS BY IMAGE:\n")
        f.write("-" * 80 + "\n")
        for r in all_results:
            f.write(f"{r['filename']:<50} | {r['document_type']:<15} | "
                   f"{r['optimal_angle']:>3}° | {r['confidence']:>6.1f}% | "
                   f"Δ{r['improvement']:>+6.1f}%\n")
        f.write("-" * 80 + "\n\n")
        
        # Statistics
        if all_results:
            avg_confidence = np.mean([r['confidence'] for r in all_results])
            avg_improvement = np.mean([r['improvement'] for r in all_results])
            improved_count = sum(1 for r in all_results if r['improvement'] > 0)
            
            f.write("OVERALL STATISTICS:\n")
            f.write(f"  Average Confidence: {avg_confidence:.2f}%\n")
            f.write(f"  Average Improvement: {avg_improvement:+.2f}%\n")
            f.write(f"  Images Improved: {improved_count}/{len(all_results)} ({improved_count/len(all_results)*100:.1f}%)\n")
            f.write(f"  Optimal Angle Distribution:\n")
            
            angle_counts = {}
            for r in all_results:
                angle_counts[r['optimal_angle']] = angle_counts.get(r['optimal_angle'], 0) + 1
            
            for angle, count in sorted(angle_counts.items()):
                f.write(f"    {angle}°: {count} images ({count/len(all_results)*100:.1f}%)\n")
    
    print("\n" + "=" * 80)
    print("WINDSURF BATCH PROCESSING COMPLETE!")
    print(f"Results saved to: {output_path}")
    print(f"Summary: {summary_file}")
    print("=" * 80)


if __name__ == "__main__":
    # Configuration
    INPUT_FOLDER = r"C:\Users\admin\OneDrive\Desktop\vertical_images"
    OUTPUT_FOLDER = r"C:\Users\admin\OneDrive\Desktop\vertical_images\windsurf_results"
    API_URL = "http://127.0.0.1:8000/documents/test-upload"
    
    print("=" * 80)
    print("WINDSURF OCR BATCH PROCESSING")
    print("FOR TESTING PURPOSE ONLY")
    print("=" * 80)
    print(f"Input Folder: {INPUT_FOLDER}")
    print(f"Output Folder: {OUTPUT_FOLDER}")
    print(f"API Endpoint: {API_URL}")
    print("=" * 80)
    
    try:
        process_all_images_windsurf(INPUT_FOLDER, OUTPUT_FOLDER, API_URL)
    except Exception as e:
        print(f"\nFATAL ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
