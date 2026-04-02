# tests/test_text_splitter.py
import pytest
from storage.text_splitter import TextSplitter  # adjust import if path differs

def test_split_text_basic():
    splitter = TextSplitter(chunk_size=5, overlap=0)
    text = "abcdef"
    chunks = splitter.split_text(text)
    assert chunks == ["abcde", "f"]

def test_split_text_overlap():
    splitter = TextSplitter(chunk_size=5, overlap=2)
    text = "abcdef"
    chunks = splitter.split_text(text)
    assert chunks == ["abcde", "def"]  # <-- correct for current splitter logic


def test_split_text_exact_chunk():
    splitter = TextSplitter(chunk_size=6, overlap=2)
    text = "abcdef"
    chunks = splitter.split_text(text)
    # Only one chunk matches the full length
    assert chunks == ["abcdef"]

def test_split_text_empty():
    splitter = TextSplitter(chunk_size=5, overlap=2)
    chunks = splitter.split_text("")
    assert chunks == []

def test_split_text_small_text():
    splitter = TextSplitter(chunk_size=10, overlap=2)
    text = "abc"
    chunks = splitter.split_text(text)
    assert chunks == ["abc"]

def test_invalid_parameters():
    with pytest.raises(ValueError):
        TextSplitter(chunk_size=0, overlap=1)
    with pytest.raises(ValueError):
        TextSplitter(chunk_size=5, overlap=-1)
    with pytest.raises(ValueError):
        TextSplitter(chunk_size=5, overlap=5)
