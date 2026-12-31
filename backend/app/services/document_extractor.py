
"""
CloudForge - Document Extraction Service

Supported formats:
    - PDF
    - DOCX
    - TXT

Responsibilities:
    1. Validate input files.
    2. Extract text from supported documents.
    3. Preserve page numbers or logical locations.
    4. Normalize extracted text.
    5. Return a consistent structured result.

This module does not upload documents to AWS.
It performs local document extraction only.
"""

from pathlib import Path
from typing import Any, Iterator

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024


# --------------------------------------------------
# CUSTOM EXCEPTIONS
# --------------------------------------------------

class DocumentValidationError(ValueError):
    """Raised when the supplied document is invalid."""


class DocumentExtractionError(RuntimeError):
    """Raised when document text cannot be extracted."""


# --------------------------------------------------
# TEXT NORMALIZATION
# --------------------------------------------------

def normalize_text(text: str) -> str:
    """
    Normalize newline characters and remove
    unnecessary whitespace around the content.
    """

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    return text.strip()


# --------------------------------------------------
# FILE VALIDATION
# --------------------------------------------------

def validate_document(file_path: str | Path) -> Path:
    """
    Validate a document before processing.

    Checks:
        - File existence.
        - Actual file status.
        - Supported extension.
        - Empty files.
        - Maximum file size.
    """

    path = Path(file_path)

    if not path.exists():
        raise DocumentValidationError(
            "The specified document does not exist."
        )

    if not path.is_file():
        raise DocumentValidationError(
            "The specified path is not a file."
        )

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file format: {extension or 'unknown'}. "
            "Supported formats are PDF, DOCX and TXT."
        )

    file_size = path.stat().st_size

    if file_size == 0:
        raise DocumentValidationError(
            "The uploaded document is empty."
        )

    if file_size > MAX_FILE_SIZE_BYTES:
        raise DocumentValidationError(
            "The document exceeds the maximum file size of 15 MB."
        )

    return path


# --------------------------------------------------
# RESULT BUILDER
# --------------------------------------------------

def build_extraction_result(
    path: Path,
    content_units: list[dict[str, Any]], 
    page_count: int | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """
    Create a consistent extraction response.

    Each content unit represents a page,
    paragraph, table or text-file location.
    """

    character_count = sum(
        len(unit["text"])
        for unit in content_units
    )

    return {
        "filename": path.name,
        "file_type": path.suffix.lower().lstrip("."),
        "file_size_bytes": path.stat().st_size,
        "extraction_status": (
            "success" if character_count > 0 else "no_text"
        ),
        "character_count": character_count,
        "page_count": page_count,
        "content_units": content_units,
        "message": message,
    }


# --------------------------------------------------
# PDF EXTRACTION
# --------------------------------------------------

def extract_pdf(path: Path) -> dict[str, Any]:
    """
    Extract text page by page from a PDF.

    Page numbers are preserved because they
    will be required for source citations.
    """

    try:
        reader = PdfReader(str(path), strict=False)

        if reader.is_encrypted:
            raise DocumentExtractionError(
                "Password-protected PDFs are not supported."
            )

        if len(reader.pages) == 0:
            raise DocumentExtractionError(
                "The PDF does not contain any pages."
            )

        content_units = []

        for page_number, page in enumerate(
            reader.pages,
            start=1
        ):
            extracted_text = page.extract_text() or ""

            cleaned_text = normalize_text(extracted_text)

            content_units.append({
                "unit_number": page_number,
                "page_number": page_number,
                "location": f"Page {page_number}",
                "start_line": None,
                "end_line": None,
                "text": cleaned_text,
            })

        has_text = any(
            unit["text"] for unit in content_units
        )

        message = None

        if not has_text:
            message = (
                "No selectable text was found. This may be an "
                "image-only or scanned PDF. OCR is not included "
                "in the current MVP."
            )

        return build_extraction_result(
            path=path,
            content_units=content_units,
            page_count=len(reader.pages),
            message=message,
        )

    except DocumentExtractionError:
        raise

    except Exception as exc:
        raise DocumentExtractionError(
            f"Unable to extract text from PDF: {path.name}."
        ) from exc


# --------------------------------------------------
# DOCX BLOCK ITERATOR
# --------------------------------------------------

def iter_docx_blocks(
    document: Any,
) -> Iterator[Paragraph | Table]:
    """
    Iterate through paragraphs and tables in their
    original body order.

    This is preferable to extracting all paragraphs
    and tables independently because their relative
    document order is preserved.
    """

    for child in document.element.body.iterchildren():

        if isinstance(child, CT_P):
            yield Paragraph(child, document)

        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


# --------------------------------------------------
# DOCX EXTRACTION
# --------------------------------------------------

def extract_docx(path: Path) -> dict[str, Any]:
    """
    Extract paragraphs and tables from DOCX.

    DOCX pagination is not reliable without a
    document-rendering engine, so we preserve
    logical paragraph/table locations instead.
    """

    try:
        document = Document(str(path))

        content_units = []

        paragraph_number = 0
        table_number = 0
        unit_number = 0

        for block in iter_docx_blocks(document):

            # Paragraph processing

            if isinstance(block, Paragraph):

                paragraph_number += 1

                extracted_text = normalize_text(block.text)

                if not extracted_text:
                    continue

                unit_number += 1

                content_units.append({
                    "unit_number": unit_number,
                    "page_number": None,
                    "location": f"Paragraph {paragraph_number}",
                    "start_line": None,
                    "end_line": None,
                    "text": extracted_text,
                })

            # Table processing

            elif isinstance(block, Table):

                table_number += 1

                extracted_rows = []

                for row in block.rows:

                    cell_values = [
                        normalize_text(cell.text)
                        for cell in row.cells
                    ]

                    if any(cell_values):
                        extracted_rows.append(
                            " | ".join(cell_values)
                        )

                table_text = normalize_text(
                    "\n".join(extracted_rows)
                )

                if not table_text:
                    continue

                unit_number += 1

                content_units.append({
                    "unit_number": unit_number,
                    "page_number": None,
                    "location": f"Table {table_number}",
                    "start_line": None,
                    "end_line": None,
                    "text": table_text,
                })

        has_text = any(
            unit["text"] for unit in content_units
        )

        message = None if has_text else (
            "No readable text was found in the DOCX document."
        )

        return build_extraction_result(
            path=path,
            content_units=content_units,
            page_count=None,
            message=message,
        )

    except Exception as exc:

        if isinstance(exc, DocumentExtractionError):
            raise

        raise DocumentExtractionError(
            f"Unable to extract text from DOCX: {path.name}."
        ) from exc


# --------------------------------------------------
# TXT EXTRACTION
# --------------------------------------------------

def extract_txt(path: Path) -> dict[str, Any]:
    """
    Extract text from a plain text file.

    UTF-8 is preferred. Windows-1252 is used
    as a fallback for common Windows text files.

    Line numbers are preserved for source references.
    """

    try:

        try:
            text = path.read_text(encoding="utf-8-sig")

        except UnicodeDecodeError:
            text = path.read_text(encoding="cp1252")

        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        lines = text.splitlines()

        nonempty_lines = [
            index
            for index, line in enumerate(lines)
            if line.strip()
        ]

        content_units = []

        if nonempty_lines:

            start_line = nonempty_lines[0] + 1
            end_line = nonempty_lines[-1] + 1

            cleaned_text = normalize_text(text)

            content_units.append({
                "unit_number": 1,
                "page_number": None,
                "location": (
                    f"Lines {start_line}-{end_line}"
                ),
                "start_line": start_line,
                "end_line": end_line,
                "text": cleaned_text,
            })

        has_text = bool(content_units)

        message = None if has_text else (
            "The text document contains no readable content."
        )

        return build_extraction_result(
            path=path,
            content_units=content_units,
            page_count=None,
            message=message,
        )

    except Exception as exc:

        if isinstance(exc, DocumentExtractionError):
            raise

        raise DocumentExtractionError(
            f"Unable to extract text from TXT: {path.name}."
        ) from exc


# --------------------------------------------------
# MAIN EXTRACTION ENTRY POINT
# --------------------------------------------------

def extract_document(
    file_path: str | Path,
) -> dict[str, Any]:
    """
    Main public function.

    Detects the format and routes the document
    to its corresponding extraction function.
    """

    path = validate_document(file_path)

    extension = path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf(path)

    if extension == ".docx":
        return extract_docx(path)

    if extension == ".txt":
        return extract_txt(path)

    raise DocumentValidationError(
        "Unsupported document format."
    )
