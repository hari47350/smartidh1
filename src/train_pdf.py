import os
import warnings
warnings.filterwarnings("ignore")

os.environ["MLFLOW_DISABLE_RUN_LOG_EMOJI"] = "true"

import mlflow
import torch
from PyPDF2 import PdfReader

# ---------- CONFIG ----------
PDF_PATH = r"C:\Users\admin\smartidh3\ml_data\pdf\Nature of Leadership.pdf"

# ---------- MLflow SETUP ----------
mlflow.set_tracking_uri("http://127.0.0.1:5000")
mlflow.set_experiment("pdf-single-test")


def extract_text_length(pdf_path):
    with open(pdf_path, "rb") as f:
        reader = PdfReader(f)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
    return len(text)


with mlflow.start_run():
    text_length = extract_text_length(PDF_PATH)

    print(f"PDF path: {PDF_PATH}")
    print(f"Extracted text length: {text_length}")

    # Log as metric
    mlflow.log_metric("pdf_text_length", text_length)

    # Dummy tensor to simulate model output
    dummy_model = torch.nn.Linear(1, 1)
    os.makedirs("experiments/checkpoints", exist_ok=True)
    model_path = "experiments/checkpoints/pdf_test_model.pt"
    torch.save(dummy_model.state_dict(), model_path)
    mlflow.log_artifact(model_path)
