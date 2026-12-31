
"""
CloudForge - Document Indexing Service

Reads extracted document chunks from Azure Blob Storage,
generates embeddings and uploads searchable records
to Azure AI Search.
"""

import json
import os
from typing import Any

from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from app.storage.blob_storage import BlobStorageService
from app.services.embedding_service import EmbeddingService


load_dotenv()

EMBEDDING_BATCH_SIZE = 32
SEARCH_UPLOAD_BATCH_SIZE = 100
EXPECTED_DIMENSIONS = 1536


class DocumentIndexingError(RuntimeError):
    """Raised when document indexing fails."""


class DocumentIndexingService:

    def __init__(self):

        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        admin_key = os.getenv("AZURE_SEARCH_ADMIN_KEY")
        index_name = os.getenv("AZURE_SEARCH_INDEX_NAME")

        if not endpoint or not admin_key or not index_name:
            raise RuntimeError(
                "Azure AI Search configuration is incomplete."
            )

        self.index_name = index_name

        self.storage = BlobStorageService()
        self.embedding_service = EmbeddingService()

        self.search_client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=AzureKeyCredential(admin_key),
        )

    def _load_extracted_document(
        self,
        document_id: str,
    ) -> dict[str, Any]:

        if (
            not document_id
            or "/" in document_id
            or "\\" in document_id
        ):
            raise ValueError("Invalid document ID.")

        blob_name = f"{document_id}/extracted.json"

        blob_client = self.storage.extracted.get_blob_client(
            blob_name
        )

        try:
            content = blob_client.download_blob().readall()

            data = json.loads(content.decode("utf-8"))

        except Exception as exc:
            raise DocumentIndexingError(
                f"Unable to retrieve extracted document: {exc}"
            ) from exc

        if data.get("document_id") != document_id:
            raise DocumentIndexingError(
                "Document ID in extracted JSON does not match."
            )

        chunks = data.get("chunks")

        if not isinstance(chunks, list) or not chunks:
            raise DocumentIndexingError(
                "No searchable chunks found in extracted document."
            )

        return data

    def _prepare_search_document(
        self,
        chunk: dict[str, Any],
        vector: list[float],
        document_id: str,
        document_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Map chunk data to the Azure Search index schema."""

        content = chunk.get("text")

        if not isinstance(content, str) or not content.strip():
            raise DocumentIndexingError(
                "A chunk contains empty or invalid text."
            )

        if len(vector) != EXPECTED_DIMENSIONS:
            raise DocumentIndexingError(
                "Embedding dimension does not match the index."
            )

        chunk_id = chunk.get("chunk_id")

        if not chunk_id:
            raise DocumentIndexingError(
                "A chunk is missing its unique chunk ID."
            )

        if chunk.get("document_id") != document_id:
            raise DocumentIndexingError(
                "Chunk document ID does not match its parent."
            )

        return {
            "chunk_id": chunk_id,
            "document_id": document_id,
            "filename": document_data.get("filename", "unknown"),
            "file_type": document_data.get("file_type", "unknown"),
            "chunk_index": int(chunk["chunk_index"]),
            "source_unit_number": chunk.get("source_unit_number"),
            "page_number": chunk.get("page_number"),
            "location": chunk.get("location") or "Unknown location",
            "start_line": chunk.get("start_line"),
            "end_line": chunk.get("end_line"),
            "content": content,
            "character_count": len(content),
            "content_vector": vector,
        }

    def index_document(
        self,
        document_id: str,
    ) -> dict[str, Any]:
        """
        Generate embeddings and index all chunks
        belonging to one uploaded document.
        """

        document_data = self._load_extracted_document(
            document_id
        )

        chunks = document_data["chunks"]

        indexed_count = 0

        try:

            for batch_start in range(
                0,
                len(chunks),
                EMBEDDING_BATCH_SIZE,
            ):

                chunk_batch = chunks[
                    batch_start:
                    batch_start + EMBEDDING_BATCH_SIZE
                ]

                texts = [
                    chunk["text"]
                    for chunk in chunk_batch
                ]

                # Generate vector embeddings.
                vectors = self.embedding_service.embed_texts(
                    texts
                )

                if len(vectors) != len(chunk_batch):
                    raise DocumentIndexingError(
                        "Embedding count does not match chunk count."
                    )

                search_documents = [
                    self._prepare_search_document(
                        chunk=chunk,
                        vector=vector,
                        document_id=document_id,
                        document_data=document_data,
                    )
                    for chunk, vector in zip(chunk_batch, vectors)
                ]

                # Upload records in smaller batches.
                for upload_start in range(
                    0,
                    len(search_documents),
                    SEARCH_UPLOAD_BATCH_SIZE,
                ):

                    upload_batch = search_documents[
                        upload_start:
                        upload_start + SEARCH_UPLOAD_BATCH_SIZE
                    ]

                    results = self.search_client.upload_documents(
                        documents=upload_batch
                    )

                    failures = [
                        result
                        for result in results
                        if not result.succeeded
                    ]

                    if failures:
                        details = [
                            {
                                "key": result.key,
                                "error": result.error_message,
                            }
                            for result in failures
                        ]

                        raise DocumentIndexingError(
                            f"Azure Search rejected documents: {details}"
                        )

                    indexed_count += len(results)

            return {
                "document_id": document_id,
                "filename": document_data.get("filename"),
                "index_name": self.index_name,
                "chunks_found": len(chunks),
                "chunks_indexed": indexed_count,
                "status": "indexed",
            }

        except DocumentIndexingError:
            raise

        except Exception as exc:
            raise DocumentIndexingError(
                f"Unable to index document: {exc}"
            ) from exc

    def close(self):

        self.search_client.close()
        self.embedding_service.close()
        self.storage.close()
