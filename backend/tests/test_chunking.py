
import pytest

from app.services.chunking import (
    split_text,
    chunk_extraction_result,
)


def test_short_text_creates_one_chunk():

    text = "CloudForge uses document-based retrieval."

    result = split_text(text)

    assert len(result) == 1
    assert result[0]["text"] == text


def test_long_text_creates_multiple_chunks():

    text = "CloudForge retrieves relevant document passages. " * 100

    result = split_text(
        text,
        chunk_size=200,
        overlap=40,
    )

    assert len(result) > 1

    for chunk in result:
        assert len(chunk["text"]) <= 200


def test_txt_chunks_preserve_line_references():

    text = "\n".join(
        f"Line {i}: CloudForge retrieval testing content."
        for i in range(1, 13)
    )

    extraction_result = {
        "filename": "sample.txt",
        "file_type": "txt",
        "content_units": [
            {
                "unit_number": 1,
                "page_number": None,
                "location": "Lines 7-18",
                "start_line": 7,
                "end_line": 18,
                "text": text,
            }
        ],
    }

    chunks = chunk_extraction_result(
        extraction_result,
        document_id="doc-test-001",
        chunk_size=100,
        overlap=20,
    )

    assert len(chunks) > 1
    assert chunks[0]["start_line"] == 7
    assert chunks[-1]["end_line"] == 18

    for chunk in chunks:
        assert chunk["start_line"] is not None
        assert chunk["end_line"] >= chunk["start_line"]


def test_pdf_chunks_preserve_page_number():

    extraction_result = {
        "filename": "sample.pdf",
        "file_type": "pdf",
        "content_units": [
            {
                "unit_number": 2,
                "page_number": 2,
                "location": "Page 2",
                "start_line": None,
                "end_line": None,
                "text": "CloudForge PDF page reference test.",
            }
        ],
    }

    chunks = chunk_extraction_result(
        extraction_result,
        document_id="doc-test-002",
    )

    assert len(chunks) == 1
    assert chunks[0]["page_number"] == 2
    assert chunks[0]["location"] == "Page 2"


def test_invalid_overlap_is_rejected():

    with pytest.raises(ValueError):
        split_text(
            "CloudForge test",
            chunk_size=100,
            overlap=100,
        )


def test_empty_text_returns_no_chunks():

    assert split_text("") == []
    assert split_text("   ") == []
