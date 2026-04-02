# embedding_server.py
from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer
import threading
from typing import Optional

app = FastAPI(title="Embedding Server with Model Cache")

# ---------------------------
# Request Schema
# ---------------------------
class EmbedRequest(BaseModel):
    text: str
    model_name: Optional[str] = "all-MiniLM-L6-v2"  # default model

# ---------------------------
# Model Cache
# ---------------------------
models = {}
cache_dir = "./models"
models_lock = threading.Lock()  # prevent race conditions

def load_model(model_name: str):
    """Load a model from cache or download if not available."""
    with models_lock:
        if model_name not in models:
            print(f"[INFO] Loading model '{model_name}' ...")
            models[model_name] = SentenceTransformer(model_name, cache_folder=cache_dir)
            print(f"[INFO] Model '{model_name}' loaded and cached.")
    return models[model_name]

# ---------------------------
# Optional: Preload models at startup
# ---------------------------
preload_models = ["all-MiniLM-L6-v2", "all-MiniLM-L12-v2"]
def preload_model_thread(name):
    try:
        load_model(name)
    except Exception as e:
        print(f"[ERROR] Failed to preload model '{name}': {e}")

for name in preload_models:
    threading.Thread(target=preload_model_thread, args=(name,), daemon=True).start()

# ---------------------------
# Embed Endpoint
# ---------------------------
@app.post("/embed")
def embed_text(req: EmbedRequest):
    try:
        model = load_model(req.model_name)
        embedding = model.encode(req.text).tolist()
        return {"embedding": embedding}
    except Exception as e:
        return {"error": str(e)}

# ---------------------------
# Root Endpoint
# ---------------------------
@app.get("/")
def root():
    """
    Root endpoint for checking server status.
    Returns the message and currently loaded models.
    Safe: will not crash if models are still loading.
    """
    try:
        with models_lock:
            loaded = list(models.keys())
    except Exception as e:
        loaded = []
        print(f"[WARN] Failed to fetch loaded models: {e}")
    return {"message": "Embedding Server is running", "loaded_models": loaded}
