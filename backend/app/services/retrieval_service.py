
"""
CloudForge - Vector Retrieval Service

Converts a user question into an embedding,
searches Azure AI Search, and returns relevant
document passages with source references.
"""

import os
from typing import Any

from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery

from app.services.embedding_service import EmbeddingService


load_dotenv()


class RetrievalServiceError(RuntimeError):
    """Raised when document retrieval fails."""


class RetrievalService:

    def __init__(self):

        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        admin_key = os.getenv("AZURE_SEARCH_ADMIN_KEY")
        index_name = os.getenv("AZURE_SEARCH_INDEX_NAME")

        if not endpoint or not admin_key or not index_name:
            raise RuntimeError(
                "Azure AI Search configuration is incomplete."
            )

        self.index_name = index_name

        self.embedding_service = EmbeddingService()

        self.search_client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=AzureKeyCredential(admin_key),
        )

    def search(
        self,
        question: str,
        top_k: int = 5,
        document_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve relevant document passages.

        Args:
            question: User's natural-language question.
            top_k: Maximum number of passages to retrieve.
            document_id: Optional restriction to one document.

        Returns:
            List of passages with their source references.
        """

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not isinstance(top_k, int) or not 1 <= top_k <= 20:
            raise ValueError("top_k must be between 1 and 20.")

        if document_id is not None:
            if (
                not isinstance(document_id, str)
                or not document_id.strip()
                or "/" in document_id
                or "\\" in document_id
            ):
                raise ValueError("Invalid document ID.")

        try:

            # Step 1: Convert the question into an embedding.
            query_vector = self.embedding_service.embed_text(
                question.strip()
            )

            # Step 2: Build the vector search query.
            vector_query = VectorizedQuery(
                vector=query_vector,
                k_nearest_neighbors=top_k,
                fields="content_vector",
                kind="vector",
            )

            # Step 3: Restrict retrieval to selected document
            # when a document ID is provided.
            search_filter = None

            if document_id is not None:
                safe_document_id = document_id.replace("'", "''")
                search_filter = (
                    f"document_id eq '{safe_document_id}'"
                )

            # Step 4: Search only indexed uploaded content.
            results = self.search_client.search(
                search_text=None,
                vector_queries=[vector_query],
                filter=search_filter,
                select=[
                    "chunk_id",
                    "document_id",
                    "filename",
                    "file_type",
                    "chunk_index",
                    "page_number",
                    "location",
                    "start_line",
                    "end_line",
                    "content",
                    "character_count",
                ],
                top=top_k,
            )

            # Step 5: Return passages and citation metadata.
            retrieved_passages = []

            for result in results:

                retrieved_passages.append({
                    "chunk_id": result.get("chunk_id"),
                    "document_id": result.get("document_id"),
                    "filename": result.get("filename"),
                    "file_type": result.get("file_type"),
                    "content": result.get("content"),
                    "score": result.get("@search.score"),
                    "source": {
                        "location": result.get("location"),
                        "page_number": result.get("page_number"),
                        "start_line": result.get("start_line"),
                        "end_line": result.get("end_line"),
                    },
                })

            return retrieved_passages

        except (ValueError, RetrievalServiceError):
            raise

        except Exception as exc:
            raise RetrievalServiceError(
                f"Azure document retrieval failed: {exc}"
            ) from exc

    def close(self):

        self.search_client.close()
        self.embedding_service.close()
