import pytest
from app.ingestion import chunk_text


def test_chunk_text_splits_and_overlaps():
    chunks = chunk_text("one two three four five six", size=4, overlap=1)
    assert chunks == ["one two three four", "four five six"]


def test_chunk_text_rejects_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_text("hello world", size=3, overlap=3)


def test_chunk_text_empty_input():
    assert chunk_text("") == []
