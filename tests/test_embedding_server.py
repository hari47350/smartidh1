import pytest
import requests

BASE_URL = "http://127.0.0.1:8000"

def test_embed_endpoint():
    resp = requests.post(f"{BASE_URL}/embed", json={"text": "Hello world"})
    assert resp.status_code == 200
    data = resp.json()
    assert "embedding" in data
    assert isinstance(data["embedding"], list)
    assert len(data["embedding"]) > 0

def test_root_endpoint():
    resp = requests.get(f"{BASE_URL}/")
    assert resp.status_code == 200
    assert "message" in resp.json()
