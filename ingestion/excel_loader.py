#ingestion/excel_loader.py

import os
import glob
from pathlib import Path
import re

try:
    import pandas as pd
except ModuleNotFoundError:
    raise ModuleNotFoundError("❌ Missing module: pandas. Install it with `pip install pandas`.")

# Optional ODS support
try:
    import odf  # noqa: F401
except ModuleNotFoundError:
    print("⚠️ Warning: ODF module not found. LibreOffice (.ods) support will not work.")
    print("Install with: pip install odfpy")

# -------------------------------
# Optional SpellChecker support
# -------------------------------
try:
    from spellchecker import SpellChecker as _BaseSpellChecker

    class _SafeSpellChecker(_BaseSpellChecker):
        pass

    spell = _SafeSpellChecker()
except Exception:
    class _DummySpellChecker:
        def unknown(self, words):
            return set()

        def correction(self, word):
            return word

    spell = _DummySpellChecker()

# --- CONFIGURATION (project-root aware) ---

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
SAMPLE_DATA_DIR = PROJECT_ROOT / "ingestion" / "sample_data"
PARSED_OUTPUT_DIR = PROJECT_ROOT / "ingestion" / "parsed_output"

PARSED_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def correct_text_spelling(text: str) -> str:
    """Same spell-correction logic as pdf/docx loaders."""
    if not text or not text.strip():
        return text

    corrected_lines = []

    for line in text.splitlines():
        if not line.strip():
            corrected_lines.append(line)
            continue

        tokens = re.findall(r"\w+|[^\w\s]", line, re.UNICODE)
        word_tokens = [t for t in tokens if t.isalpha()]

        try:
            misspelled = spell.unknown(word_tokens)
        except Exception:
            corrected_lines.append(line)
            continue

        new_tokens = []
        for tok in tokens:
            if tok.isalpha() and tok in misspelled:
                try:
                    corr = spell.correction(tok)
                    new_tokens.append(corr or tok)
                except Exception:
                    new_tokens.append(tok)
            else:
                new_tokens.append(tok)

        rebuilt = ""
        for i, tok in enumerate(new_tokens):
            if i == 0:
                rebuilt += tok
            else:
                if re.match(r"[.,!?;:]", tok):
                    rebuilt += tok
                else:
                    rebuilt += " " + tok

        corrected_lines.append(rebuilt)

    return "\n".join(corrected_lines)


def save_text_to_file(source_path: str, text_content: str, output_dir: Path = None):
    """
    Saves extracted text content to a .txt file.
    """
    try:
        if output_dir is None:
            output_dir = PARSED_OUTPUT_DIR
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        base_name = os.path.basename(source_path)
        file_name_without_ext, _ = os.path.splitext(base_name)
        output_filename = f"{file_name_without_ext}_parsed.txt"
        output_path = output_dir / output_filename

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text_content)

        print(f"✅ Successfully saved parsed output to: {output_path}")
    except Exception as e:
        print(f"❌ Error saving file: {e}")


# =========================
# Low-level loaders
# =========================

def load_excel(file_path: str) -> dict:
    """
    Load Excel workbook (.xlsx, .xls, .xlsm) and extract sheet-wise text.
    Returns a dictionary with 'content' (list of sheets) and metadata.
    """
    file_path = Path(file_path)
    try:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        xls = pd.ExcelFile(file_path)
        content = []

        for idx, sheet_name in enumerate(xls.sheet_names, start=1):
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            text = df.fillna("").to_string(index=False)
            content.append({
                "page": idx,
                "sheet_name": sheet_name,
                "text": text,
            })

        return {
            "file_name": file_path.name,
            "file_type": "excel",
            "content": content,
            "metadata": {
                "num_sheets": len(xls.sheet_names),
                "size_bytes": file_path.stat().st_size,
            },
        }

    except Exception as e:
        raise RuntimeError(f"Failed to load Excel file '{file_path}': {e}")


def load_csv(file_path: str) -> dict:
    """
    Load CSV file and flatten its rows to text.
    """
    file_path = Path(file_path)
    try:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        df = pd.read_csv(file_path)
        text = df.fillna("").to_string(index=False)

        return {
            "file_name": file_path.name,
            "file_type": "csv",
            "content": [
                {
                    "page": 1,
                    "sheet_name": "CSV",
                    "text": text,
                }
            ],
            "metadata": {
                "num_sheets": 1,
                "size_bytes": file_path.stat().st_size,
            },
        }

    except Exception as e:
        raise RuntimeError(f"Failed to load CSV file '{file_path}': {e}")


def load_ods(file_path: str) -> dict:
    """
    Load LibreOffice ODS file using pandas with engine="odf".
    """
    file_path = Path(file_path)
    try:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        df = pd.read_excel(file_path, engine="odf")
        text = df.fillna("").to_string(index=False)

        return {
            "file_name": file_path.name,
            "file_type": "ods",
            "content": [
                {
                    "page": 1,
                    "sheet_name": "ODS",
                    "text": text,
                }
            ],
            "metadata": {
                "num_sheets": 1,
                "size_bytes": file_path.stat().st_size,
            },
        }

    except Exception as e:
        raise RuntimeError(f"Failed to load ODS file '{file_path}': {e}")


# =========================
# Worker-facing API
# =========================

def extract_from_excel_any(file_path: str) -> dict:
    """
    Used by worker.py.
    Detects extension and:
    - load_excel / load_csv / load_ods
    - merges all sheet texts into one big string
    - spell-corrects it
    Returns: {"text": "...", "metadata": {...}}
    """
    file_path = str(file_path)
    ext = os.path.splitext(file_path)[1].lower()

    try:
        if ext in [".xlsx", ".xls", ".xlsm"]:
            data = load_excel(file_path)
        elif ext == ".csv":
            data = load_csv(file_path)
        elif ext == ".ods":
            data = load_ods(file_path)
        else:
            return {"text": "", "error": f"Unsupported spreadsheet extension: {ext}"}

        parts = []
        for sheet in data["content"]:
            header = f"--- PAGE {sheet['page']}: {sheet['sheet_name']} ---"
            parts.append(header)
            parts.append(sheet["text"])

        full_text = "\n\n".join(parts)
        corrected = correct_text_spelling(full_text)

        return {"text": corrected, "metadata": data.get("metadata", {})}

    except Exception as e:
        print(f"❌ [excel_loader] Error while extracting from spreadsheet '{file_path}': {e}")
        return {"text": "", "error": str(e)}


if __name__ == "__main__":
    # CLI demo: process any supported files in sample_data
    files_to_process = (
        glob.glob(str(SAMPLE_DATA_DIR / "*.csv")) +
        glob.glob(str(SAMPLE_DATA_DIR / "*.xlsx")) +
        glob.glob(str(SAMPLE_DATA_DIR / "*.xls")) +
        glob.glob(str(SAMPLE_DATA_DIR / "*.xlsm")) +
        glob.glob(str(SAMPLE_DATA_DIR / "*.ods"))
    )

    if not files_to_process:
        print(f"❌ No supported files found in {SAMPLE_DATA_DIR}. Add CSV, Excel, or ODS files.")
    else:
        print(f"🔍 Found {len(files_to_process)} file(s) to process.")

        for fp in files_to_process:
            print(f"\n--- Processing: {os.path.basename(fp)} ---")
            result = extract_from_excel_any(fp)
            if result.get("text"):
                save_text_to_file(fp, result["text"], PARSED_OUTPUT_DIR)
