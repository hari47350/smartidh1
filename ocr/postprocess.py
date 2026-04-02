"""
This script performs post-processing on the raw JSON output from the
hybrid extractor (layout_parser.py). Its primary goals are:

1.  Filter out low-confidence text blocks (if confidence is present).
2.  Merge individual text blocks into coherent paragraphs.
3.  Save the cleaned, merged paragraph data to a new JSON file,
    preserving the page structure.

It can be:
1. Imported as a module by api.py (using run_postprocessing_pipeline)
2. Run as a standalone script (using main)
"""

import os
import sys
import json
import numpy as np

# --- Configuration ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_INPUT_FOLDER = os.path.join(SCRIPT_DIR, "sample_outputs_raw")
POSTPROCESSED_FOLDER = os.path.join(SCRIPT_DIR, "sample_outputs_processed")

# --- Tunable Parameters ---
CONFIDENCE_THRESHOLD = 0.75
VERTICAL_MERGE_THRESHOLD = 8
HORIZONTAL_MERGE_THRESHOLD = 50

# --- Helper Functions (Moved to top level for import) ---

def get_axis_aligned_bbox(polygon_bbox: list) -> list:
    """Converts various bbox formats to a standard [min_x, min_y, max_x, max_y]."""
    try:
        if polygon_bbox and isinstance(polygon_bbox[0], list):
            min_x = min(p[0] for p in polygon_bbox)
            min_y = min(p[1] for p in polygon_bbox)
            max_x = max(p[0] for p in polygon_bbox)
            max_y = max(p[1] for p in polygon_bbox)
            return [min_x, min_y, max_x, max_y]
        elif len(polygon_bbox) == 4 and all(isinstance(p, (int, float)) for p in polygon_bbox):
            x1, y1, x2, y2 = polygon_bbox
            return [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
        else:
            return [0, 0, 0, 0]
    except Exception:
        return [0, 0, 0, 0]

def merge_text_blocks(blocks: list[dict]) -> tuple[list[dict], dict]:

    """Filters and merges spatially-close text blocks into paragraphs."""
    if not blocks:
        return [], {'raw': 0, 'valid': 0, 'merged': 0}

    standardized_blocks = []
    for block in blocks:
        if ('content' in block and block['content'] and
            'bbox' in block and block['bbox']):
            std_block = {
                'text': block['content'],
                'bbox': block['bbox'],
                'confidence': block.get('confidence', 1.0) 
            }
            if std_block['confidence'] >= CONFIDENCE_THRESHOLD:
                standardized_blocks.append(std_block)
            
    initial_count = len(blocks)
    filtered_count = len(standardized_blocks)

    if not standardized_blocks:
        stats = {'raw': initial_count, 'valid': 0, 'merged': 0}
        return [], stats

    for block in standardized_blocks:
        block['aabb'] = get_axis_aligned_bbox(block['bbox'])
        if block['aabb'] == [0, 0, 0, 0]: continue
        block['height'] = block['aabb'][3] - block['aabb'][1]

    standardized_blocks = [b for b in standardized_blocks if 'aabb' in b and 'height' in b]
    if not standardized_blocks:
        stats = {'raw': initial_count, 'valid': 0, 'merged': 0}
        return [], stats

    sorted_blocks = sorted(standardized_blocks, key=lambda b: (b['aabb'][1], b['aabb'][0]))
    merged_paragraphs = []
    current_para = sorted_blocks[0]

    for next_block in sorted_blocks[1:]:
        current_aabb = current_para['aabb']
        next_aabb = next_block['aabb']
        vertical_gap = next_aabb[1] - current_aabb[3]
        horizontal_gap = abs(next_aabb[0] - current_aabb[0])
        dynamic_v_threshold = max(VERTICAL_MERGE_THRESHOLD, next_block.get('height', 15) * 1.2)

        if (vertical_gap < dynamic_v_threshold and
            horizontal_gap < HORIZONTAL_MERGE_THRESHOLD):
            current_para['text'] += " " + next_block['text']
            len1 = len(current_para['text'])
            len2 = len(next_block['text'])
            current_para['confidence'] = ((current_para['confidence'] * len1) +
                                          (next_block['confidence'] * len2)) / (len1 + len2)
            merged_aabb = [
                min(current_aabb[0], next_aabb[0]),
                min(current_aabb[1], next_aabb[1]),
                max(current_aabb[2], next_aabb[2]),
                max(current_aabb[3], next_aabb[3])
            ]
            current_para['aabb'] = merged_aabb
            current_para['height'] = merged_aabb[3] - merged_aabb[1]
        else:
            current_para['bbox'] = current_para.pop('aabb')
            current_para.pop('height', None)
            merged_paragraphs.append(current_para)
            current_para = next_block
            if 'aabb' in current_para:
                 current_para['height'] = current_para.get('aabb', [0,0,0,0])[3] - current_para.get('aabb', [0,0,0,0])[1]
            else:
                current_para['height'] = 15

    current_para['bbox'] = current_para.pop('aabb')
    current_para.pop('height', None)
    merged_paragraphs.append(current_para)
    
    stats = {'raw': initial_count, 'valid': filtered_count, 'merged': len(merged_paragraphs)}
    print(f"    > Filtered: {initial_count} raw blocks -> {filtered_count} valid text blocks")
    print(f"    > Merged:   {filtered_count} text blocks -> {len(merged_paragraphs)} paragraphs")
    return merged_paragraphs, stats

# --- Main Pipeline Function (for API) ---

def run_postprocessing_pipeline(raw_json_path: str, processed_output_folder: str) -> str:
    """
    Runs the Step 2 Post-Processing on a single raw JSON file.
    Saves the processed JSON and returns its path.
    """
    if not raw_json_path or not os.path.exists(raw_json_path):
        print(f"  > Skipping Post-processing: Raw JSON file not found at {raw_json_path}")
        return None

    json_name = os.path.basename(raw_json_path)
    output_file_path = os.path.join(processed_output_folder, json_name)
    print(f"\n--- [Worker] Running Post-Processing: {json_name} ---")

    try:
        with open(raw_json_path, 'r', encoding='utf-8') as f:
            raw_page_data = json.load(f)

        if not isinstance(raw_page_data, list):
            print(f"  > Skipping {json_name}: Expected a list, got {type(raw_page_data)}")
            return None

        processed_document = []
        total_raw_blocks, total_valid_blocks, total_merged_paras = 0, 0, 0

        for page in raw_page_data:
            page_text_blocks = []
            page_num = page.get('page_number', 'Unknown')
            
            if 'page_data' in page and isinstance(page['page_data'], list):
                for block in page['page_data']:
                    if block.get('type') == 'Text_Line':
                        page_text_blocks.append(block)

            if not page_text_blocks:
                print(f"  > Page {page_num}: No 'Text_Line' blocks found.")
                merged_paragraphs = []
                stats = {'raw': 0, 'valid': 0, 'merged': 0}
            else:
                print(f"  > Processing Page {page_num}:")
                merged_paragraphs, stats = merge_text_blocks(page_text_blocks)
                
            total_raw_blocks += stats['raw']
            total_valid_blocks += stats['valid']
            total_merged_paras += stats['merged']

            processed_document.append({
                "page_number": page.get('page_number'),
                "page_width": page.get('page_width'),
                "page_height": page.get('page_height'),
                "paragraphs": merged_paragraphs
            })

        with open(output_file_path, 'w', encoding='utf-8') as f:
            json.dump(processed_document, f, indent=2, ensure_ascii=False)

        print(f"  > TOTALS: Filtered {total_raw_blocks} -> {total_valid_blocks} valid.")
        print(f"  > TOTALS: Merged {total_valid_blocks} -> {total_merged_paras} paragraphs.")
        print(f"  > Successfully created processed file: {output_file_path}")
        return output_file_path

    except Exception as e:
        print(f"❌ Failed to post-process {json_name}. Error: {repr(e)}\n")
        return None

# --- Main execution block (for standalone script) ---
def main():
    """
    Main function to drive post-processing from the command line.
    """
    if not os.path.exists(RAW_INPUT_FOLDER):
        print(f"❌ ERROR: The raw input folder '{RAW_INPUT_FOLDER}' was not found.")
        print("Please run the 'layout_parser.py' script first.")
        sys.exit(1)

    os.makedirs(POSTPROCESSED_FOLDER, exist_ok=True)
    print(f"Looking for raw JSON files in: {RAW_INPUT_FOLDER}")
    print(f"Saving processed files to: {POSTPROCESSED_FOLDER}\n")

    json_files = [f for f in os.listdir(RAW_INPUT_FOLDER) if f.lower().endswith('.json')]

    if not json_files:
        print("❌ ERROR: No raw JSON files found in", RAW_INPUT_FOLDER)
        sys.exit(1)

    print(f"Found {len(json_files)} files to process...")

    for json_name in json_files:
        print(f"--- Processing {json_name} ---")
        input_file_path = os.path.join(RAW_INPUT_FOLDER, json_name)
        
        # Use the main pipeline function
        run_postprocessing_pipeline(input_file_path, POSTPROCESSED_FOLDER)

if __name__ == "__main__":
    main()

