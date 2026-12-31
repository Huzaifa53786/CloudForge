
from pathlib import Path

import pytest
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.services.document_extractor import (
    DocumentValidationError,
    extract_document,
    MAX_FILE_SIZE_BYTES,
)


def create_pdf(path: Path, page_texts: list[str]) -> None:
    """Create a small PDF for automated testing."""

    pdf = canvas.Canvas(str(path), pagesize=letter)

    for index, text in enumerate(page_texts):
        pdf.drawString(72, 720, text)

        if index < len(page_texts) - 1:
            pdf.showPage()

    pdf.save()


# --------------------------------------------------
# PDF TESTS
# --------------------------------------------------

def test_pdf_extraction_preserves_page_numbers(tmp_path):

    pdf_path = tmp_path / "sample.pdf"

    create_pdf(
        pdf_path,
        [
            "CloudForge PDF extraction test.",
            "RAG stands for Retrieval Augmented Generation.",
        ],
    )

    result = extract_document(pdf_path)

    assert result["file_type"] == "pdf"
    assert result["extraction_status"] == "success"
    assert result["page_count"] == 2

    assert (
        result["content_units"][0]["page_number"] == 1
    )

    assert (
        result["content_units"][1]["page_number"] == 2
    )

    assert (
        "CloudForge"
        in result["content_units"][0]["text"]
    )


def test_blank_pdf_returns_no_text_status(tmp_path):

    pdf_path = tmp_path / "blank.pdf"

    create_pdf(pdf_path, [""])

    result = extract_document(pdf_path)

    assert result["extraction_status"] == "no_text"
    assert result["page_count"] == 1
    assert "OCR" in result["message"]


# --------------------------------------------------
# DOCX TESTS
# --------------------------------------------------

def test_docx_extracts_paragraphs_and_tables(tmp_path):

    docx_path = tmp_path / "sample.docx"

    document = Document()

    document.add_paragraph(
        "CloudForge document extraction test."
    )

    document.add_paragraph(
        "RAG retrieves relevant document passages."
    )

    table = document.add_table(rows=1, cols=2)

    table.rows[0].cells[0].text = "Feature"
    table.rows[0].cells[1].text = "Purpose"

    table.add_row().cells[0].text = "Document Upload"
    table.rows[1].cells[1].text = "Accept study material"

    document.save(docx_path)

    result = extract_document(docx_path)

    assert result["file_type"] == "docx"
    assert result["extraction_status"] == "success"

    extracted_text = "\n".join(
        unit["text"]
        for unit in result["content_units"]
    )

    assert "CloudForge" in extracted_text
    assert "RAG retrieves" in extracted_text
    assert "Document Upload" in extracted_text
    assert result["page_count"] is None


# --------------------------------------------------
# TXT TESTS
# --------------------------------------------------

def test_txt_extraction_preserves_line_locations(tmp_path):

    txt_path = tmp_path / "sample.txt"

    txt_path.write_text(
        "\nCloudForge is a document assistant.\n"
        "It uses retrieval augmented generation.\n",
        encoding="utf-8",
    )

    result = extract_document(txt_path)

    assert result["file_type"] == "txt"
    assert result["extraction_status"] == "success"

    unit = result["content_units"][0]

    assert unit["start_line"] == 2
    assert unit["end_line"] == 3

    assert (
        "retrieval augmented generation"
        in unit["text"]
    )


# --------------------------------------------------
# VALIDATION TESTS
# --------------------------------------------------

def test_unsupported_file_format_is_rejected(tmp_path):

    file_path = tmp_path / "sample.png"

    file_path.write_bytes(b"sample content")

    with pytest.raises(DocumentValidationError):
        extract_document(file_path)


def test_empty_file_is_rejected(tmp_path):

    file_path = tmp_path / "empty.txt"

    file_path.write_bytes(b"")

    with pytest.raises(DocumentValidationError):
        extract_document(file_path)


def test_oversized_file_is_rejected(tmp_path):

    file_path = tmp_path / "large.txt"

    file_path.write_bytes(
        b"A" * (MAX_FILE_SIZE_BYTES + 1)
    )

    with pytest.raises(DocumentValidationError):
        extract_document(file_path)


def test_missing_file_is_rejected(tmp_path):

    file_path = tmp_path / "missing.pdf"

    with pytest.raises(DocumentValidationError):
        extract_document(file_path)
