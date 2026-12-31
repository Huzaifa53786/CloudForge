
"""
CloudForge - Document Ingestion Service

Pipeline:
1. Validate and extract the document.
2. Generate a unique document ID.
3. Divide extracted content into searchable chunks.
4. Upload the original document to Azure Blob Storage.
5. Upload extracted content and chunks as JSON.
6. Return ingestion metadata.
"""

from pathlib import Path
from uuid import uuid4

from app.services.document_extractor import extract_document
from app.services.chunking import (
    chunk_extraction_result,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_CHUNK_OVERLAP,
)
from app.storage.blob_storage import BlobStorageService


class DocumentIngestionError(RuntimeError):
    """Raised when document ingestion fails."""


def ingest_document(file_path: str | Path) -> dict:
    """
    Extract, chunk and upload a document.

    Supports PDF, DOCX and TXT.
    """

    path = Path(file_path)

    # Step 1: Extract and validate document.
    extraction_result = extract_document(path)

    # Step 2: Generate unique document ID.
    document_id = f"doc-{uuid4().hex}"

    # Step 3: Generate searchable chunks.
    chunks = chunk_extraction_result(
        extraction_result=extraction_result,
        document_id=document_id,
        chunk_size=DEFAULT_CHUNK_SIZE,
        overlap=DEFAULT_CHUNK_OVERLAP,
    )

    storage = None
    original_upload = None

    try:
        # Step 4: Connect to Azure.
        storage = BlobStorageService()

        # Step 5: Upload original document.
        original_upload = storage.upload_document(
            str(path),
            document_id,
        )

        # Step 6: Prepare extracted content and chunks.
        extracted_data = {
            **extraction_result,
            "document_id": document_id,
            "chunking": {
                "chunk_size_characters": DEFAULT_CHUNK_SIZE,
                "overlap_characters": DEFAULT_CHUNK_OVERLAP,
                "chunk_count": len(chunks),
            },
            "chunks": chunks,
        }

        # Step 7: Upload extracted JSON.
        extracted_upload = storage.upload_extracted_content(
            document_id,
            extracted_data,
        )

        # Step 8: Return ingestion metadata.
        return {
            "document_id": document_id,
            "filename": path.name,
            "file_type": extraction_result["file_type"],
            "extraction_status": extraction_result[
                "extraction_status"
            ],
            "character_count": extraction_result[
                "character_count"
            ],
            "content_unit_count": len(
                extraction_result["content_units"]
            ),
            "chunk_count": len(chunks),
            "chunk_size_characters": DEFAULT_CHUNK_SIZE,
            "chunk_overlap_characters": DEFAULT_CHUNK_OVERLAP,
            "original_blob": original_upload["blob_name"],
            "extracted_blob": extracted_upload["blob_name"],
            "status": "ingested",
        }

    except Exception as exc:

        # Attempt cleanup if original upload succeeded
        # but a later ingestion operation failed.
        cleanup_message = ""

        if storage is not None and original_upload is not None:
            try:
                storage.delete_document(
                    original_upload["blob_name"]
                )
            except Exception as cleanup_error:
                cleanup_message = (
                    " Original document cleanup failed: "
                    f"{cleanup_error}"
                )

        raise DocumentIngestionError(
            f"Document ingestion failed: {exc}."
            f"{cleanup_message}"
        ) from exc

    finally:
        if storage is not None:
            storage.close()
