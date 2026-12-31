
"""
CloudForge - Full Document Content Service

Loads complete extracted document content from Azure Blob Storage.

Supports the actual ingestion schema:
- text: original extracted chunk text
- content: normalized text field used internally

Returns ALL chunks belonging to a selected document,
in their original order.

Used by:
- Document summarization
- Flashcard generation
- MCQ generation
"""

import re
from typing import Any

from app.storage.blob_storage import BlobStorageService


DOCUMENT_ID_PATTERN = re.compile(
    r"^[A-Za-z0-9_-]{1,128}$"
)


class DocumentContentServiceError(RuntimeError):
    """Raised when full document content cannot be loaded."""


class DocumentContentService:

    def __init__(
        self,
        storage: BlobStorageService | None = None,
    ):
        """
        Initialize the document content service.

        An optional storage instance can be supplied
        to make the service easier to test.
        """

        self.storage = storage or BlobStorageService()
        self._owns_storage = storage is None

    # --------------------------------------------------
    # DOCUMENT ID VALIDATION
    # --------------------------------------------------

    @staticmethod
    def _validate_document_id(document_id: str) -> None:

        if (
            not isinstance(document_id, str)
            or not DOCUMENT_ID_PATTERN.fullmatch(document_id)
        ):
            raise ValueError("Invalid document ID.")

    # --------------------------------------------------
    # CHUNK NORMALIZATION
    # --------------------------------------------------

    @staticmethod
    def _normalize_chunk(
        chunk: dict[str, Any],
        document_id: str,
        original_position: int,
    ) -> dict[str, Any]:
        """
        Normalize an extracted document chunk.

        The ingestion pipeline stores extracted text
        under the key "text".

        The study-generation pipeline expects "content".

        This method supports both schemas.
        """

        content = chunk.get("content")

        # Support the original ingestion schema.
        if not isinstance(content, str) or not content.strip():
            content = chunk.get("text")

        if not isinstance(content, str) or not content.strip():
            raise DocumentContentServiceError(
                f"Chunk at position {original_position} "
                "has missing or invalid text/content."
            )

        chunk_document_id = chunk.get("document_id")

        if (
            chunk_document_id is not None
            and chunk_document_id != document_id
        ):
            raise DocumentContentServiceError(
                "A chunk contains a mismatched document ID."
            )

        chunk_index = chunk.get(
            "chunk_index",
            original_position,
        )

        if (
            isinstance(chunk_index, bool)
            or not isinstance(chunk_index, int)
            or chunk_index < 0
        ):
            raise DocumentContentServiceError(
                f"Chunk at position {original_position} "
                "has an invalid chunk index."
            )

        original_source = chunk.get("source") or {}

        if not isinstance(original_source, dict):
            raise DocumentContentServiceError(
                f"Chunk at position {original_position} "
                "has invalid source metadata."
            )

        # Support metadata stored either directly on
        # the chunk or inside its source dictionary.
        source_fields = (
            "source_unit_number",
            "page_number",
            "location",
            "start_line",
            "end_line",
        )

        source = {}

        for field in source_fields:

            value = chunk.get(field)

            if value is None:
                value = original_source.get(field)

            if value is not None:
                source[field] = value

        normalized_chunk = dict(chunk)

        # Standardize the internal content field.
        normalized_chunk.update({
            "document_id": document_id,
            "chunk_index": chunk_index,
            "content": content.strip(),
            "character_count": len(content.strip()),
            "source": source,
        })

        return normalized_chunk

    # --------------------------------------------------
    # LOAD COMPLETE DOCUMENT
    # --------------------------------------------------

    def load_document(
        self,
        document_id: str,
    ) -> dict[str, Any]:
        """
        Load every extracted chunk of a document.

        Returns document metadata and all chunks,
        sorted in their original document order.
        """

        self._validate_document_id(document_id)

        try:

            # Step 1: Download extracted JSON.
            extracted_data = (
                self.storage.download_extracted_content(
                    document_id
                )
            )

            if not isinstance(extracted_data, dict):
                raise DocumentContentServiceError(
                    "Stored document metadata is invalid."
                )

            # Step 2: Verify document identity.
            stored_document_id = extracted_data.get(
                "document_id"
            )

            if (
                stored_document_id is not None
                and stored_document_id != document_id
            ):
                raise DocumentContentServiceError(
                    "Requested document does not match "
                    "the stored document."
                )

            # Step 3: Get complete chunks list.
            raw_chunks = extracted_data.get("chunks")

            if not isinstance(raw_chunks, list):
                raise DocumentContentServiceError(
                    "Stored document does not contain "
                    "a valid chunks list."
                )

            if not raw_chunks:
                raise DocumentContentServiceError(
                    "The selected document has no extracted chunks."
                )

            # Step 4: Normalize and validate all chunks.
            normalized_chunks = []

            for position, chunk in enumerate(raw_chunks):

                if not isinstance(chunk, dict):
                    raise DocumentContentServiceError(
                        f"Chunk at position {position} "
                        "must be an object."
                    )

                normalized_chunk = self._normalize_chunk(
                    chunk=chunk,
                    document_id=document_id,
                    original_position=position,
                )

                normalized_chunks.append(normalized_chunk)

            # Step 5: Verify unique chunk indices.
            chunk_indices = [
                chunk["chunk_index"]
                for chunk in normalized_chunks
            ]

            if len(chunk_indices) != len(set(chunk_indices)):
                raise DocumentContentServiceError(
                    "Document contains duplicate chunk indices."
                )

            # Step 6: Restore original document order.
            normalized_chunks.sort(
                key=lambda chunk: chunk["chunk_index"]
            )

            # Step 7: Calculate document statistics.
            total_characters = sum(
                len(chunk["content"])
                for chunk in normalized_chunks
            )

            filename = extracted_data.get("filename")

            if not filename:
                filename = normalized_chunks[0].get(
                    "filename",
                    "Unknown document",
                )

            return {
                "document_id": document_id,
                "filename": filename,
                "file_type": extracted_data.get("file_type"),
                "character_count": total_characters,
                "chunk_count": len(normalized_chunks),
                "chunks": normalized_chunks,
                "status": "loaded",
            }

        except DocumentContentServiceError:
            raise

        except Exception as exc:
            raise DocumentContentServiceError(
                f"Could not load complete document: {exc}"
            ) from exc

    # --------------------------------------------------
    # CLEANUP
    # --------------------------------------------------

    def close(self):

        if self._owns_storage:
            self.storage.close()
