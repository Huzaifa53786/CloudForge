
"""
CloudForge - Document Chunking Service

Splits extracted document text into smaller passages
while preserving source references.

These chunks will later be embedded and indexed
in Azure AI Search.
"""

from typing import Any


DEFAULT_CHUNK_SIZE = 1200
DEFAULT_CHUNK_OVERLAP = 180


def split_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    """
    Split text into overlapping chunks.

    Prefer paragraph, line and sentence boundaries.
    Fall back to word boundaries when necessary.

    Character offsets refer to the stripped source text.
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    if not isinstance(text, str):
        raise TypeError("Text must be a string.")

    source = text.strip()

    if not source:
        return []

    results = []
    start = 0

    while start < len(source):

        end = min(start + chunk_size, len(source))

        # Prefer natural boundaries instead of cutting
        # sentences or paragraphs unnecessarily.
        if end < len(source):

            minimum_boundary = start + int(chunk_size * 0.60)

            separators = (
                "\n\n",
                "\n",
                ". ",
                "? ",
                "! ",
                "; ",
                " ",
            )

            for separator in separators:

                boundary = source.rfind(
                    separator,
                    minimum_boundary,
                    end,
                )

                if boundary != -1:
                    end = boundary + len(separator)
                    break

        raw_chunk = source[start:end]

        # Calculate actual offsets after trimming whitespace.
        left_trim = len(raw_chunk) - len(raw_chunk.lstrip())
        right_trim = len(raw_chunk.rstrip())

        actual_start = start + left_trim
        actual_end = start + right_trim

        chunk_content = raw_chunk.strip()

        if chunk_content:
            results.append({
                "start_offset": actual_start,
                "end_offset": actual_end,
                "text": chunk_content,
            })

        if end >= len(source):
            break

        # Create overlap between consecutive chunks.
        next_start = max(start + 1, end - overlap)

        # Prefer starting overlap at a word boundary.
        while (
            next_start < end
            and next_start < len(source)
            and not source[next_start - 1].isspace()
            and not source[next_start].isspace()
        ):
            next_start += 1

        start = next_start

    return results


def chunk_extraction_result(
    extraction_result: dict[str, Any],
    document_id: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    """
    Convert an extraction result into searchable chunks.

    Each chunk retains its original document metadata
    and page, paragraph, table or line reference.
    """

    if not document_id or "/" in document_id or "\\" in document_id:
        raise ValueError("Invalid document ID.")

    if not isinstance(extraction_result, dict):
        raise TypeError("Extraction result must be a dictionary.")

    content_units = extraction_result.get("content_units")

    if not isinstance(content_units, list):
        raise ValueError("Extraction result has no valid content units.")

    filename = extraction_result.get("filename", "unknown")
    file_type = extraction_result.get("file_type", "unknown")

    all_chunks = []

    for unit in content_units:

        if not isinstance(unit, dict):
            continue

        unit_text = unit.get("text", "")

        if not isinstance(unit_text, str) or not unit_text.strip():
            continue

        source_text = unit_text.strip()

        text_chunks = split_text(
            source_text,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        for chunk in text_chunks:

            start_offset = chunk["start_offset"]
            end_offset = chunk["end_offset"]

            original_start_line = unit.get("start_line")

            start_line = None
            end_line = None

            location = unit.get("location", "Unknown location")

            # Calculate more precise line references for TXT.
            if original_start_line is not None:

                start_line = (
                    original_start_line
                    + source_text[:start_offset].count("\n")
                )

                last_character = max(start_offset, end_offset - 1)

                end_line = (
                    original_start_line
                    + source_text[:last_character].count("\n")
                )

                location = f"Lines {start_line}-{end_line}"

            chunk_index = len(all_chunks) + 1

            all_chunks.append({
                "chunk_id": (
                    f"{document_id}-{chunk_index:06d}"
                ),
                "document_id": document_id,
                "filename": filename,
                "file_type": file_type,
                "chunk_index": chunk_index,
                "source_unit_number": unit.get("unit_number"),
                "page_number": unit.get("page_number"),
                "location": location,
                "start_line": start_line,
                "end_line": end_line,
                "text": chunk["text"],
                "character_count": len(chunk["text"]),
            })

    return all_chunks
