
"""
CloudForge - Azure AI Search Index Service

Creates the vector search index used by CloudForge RAG.

Stores:
- Document identifiers
- Original filenames
- Extracted text
- Page and line references
- 1536-dimensional embedding vectors
"""

import os

from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ResourceNotFoundError

from azure.search.documents.indexes import SearchIndexClient

from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    HnswParameters,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SearchableField,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)


load_dotenv()

EXPECTED_DIMENSIONS = 1536
VECTOR_FIELD_NAME = "content_vector"
VECTOR_PROFILE_NAME = "cf-vector-profile"


class SearchIndexService:

    def __init__(self):

        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        admin_key = os.getenv("AZURE_SEARCH_ADMIN_KEY")
        self.index_name = os.getenv("AZURE_SEARCH_INDEX_NAME")

        if not endpoint or not admin_key or not self.index_name:
            raise RuntimeError(
                "Azure AI Search configuration is incomplete."
            )

        self.client = SearchIndexClient(
            endpoint=endpoint,
            credential=AzureKeyCredential(admin_key),
        )

    def _build_index(self) -> SearchIndex:
        """Build the CloudForge vector index schema."""

        fields = [

            # Unique identifier for every searchable chunk.
            SimpleField(
                name="chunk_id",
                type=SearchFieldDataType.String,
                key=True,
            ),

            # Document metadata.
            SimpleField(
                name="document_id",
                type=SearchFieldDataType.String,
                filterable=True,
            ),

            SearchableField(
                name="filename",
                type=SearchFieldDataType.String,
                filterable=True,
            ),

            SimpleField(
                name="file_type",
                type=SearchFieldDataType.String,
                filterable=True,
            ),

            SimpleField(
                name="chunk_index",
                type=SearchFieldDataType.Int32,
                filterable=True,
                sortable=True,
            ),

            SimpleField(
                name="source_unit_number",
                type=SearchFieldDataType.Int32,
                filterable=True,
            ),

            # Source citation metadata.
            SimpleField(
                name="page_number",
                type=SearchFieldDataType.Int32,
                filterable=True,
            ),

            SearchableField(
                name="location",
                type=SearchFieldDataType.String,
                filterable=True,
            ),

            SimpleField(
                name="start_line",
                type=SearchFieldDataType.Int32,
                filterable=True,
            ),

            SimpleField(
                name="end_line",
                type=SearchFieldDataType.Int32,
                filterable=True,
            ),

            # Human-readable extracted content.
            SearchableField(
                name="content",
                type=SearchFieldDataType.String,
            ),

            SimpleField(
                name="character_count",
                type=SearchFieldDataType.Int32,
            ),

            # Numerical embedding vector.
            SearchField(
                name=VECTOR_FIELD_NAME,
                type=SearchFieldDataType.Collection(
                    SearchFieldDataType.Single
                ),
                searchable=True,
                vector_search_dimensions=EXPECTED_DIMENSIONS,
                vector_search_profile_name=VECTOR_PROFILE_NAME,
            ),
        ]

        vector_search = VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(
                    name="cf-hnsw",
                    parameters=HnswParameters(
                        metric="cosine"
                    ),
                )
            ],
            profiles=[
                VectorSearchProfile(
                    name=VECTOR_PROFILE_NAME,
                    algorithm_configuration_name="cf-hnsw",
                )
            ],
        )

        return SearchIndex(
            name=self.index_name,
            fields=fields,
            vector_search=vector_search,
        )

    def create_index_if_missing(self):

        # Avoid overwriting an existing index.
        try:
            existing = self.client.get_index(self.index_name)

            existing_fields = {
                field.name: field
                for field in existing.fields
            }

            vector_field = existing_fields.get(VECTOR_FIELD_NAME)

            if vector_field is None:
                raise RuntimeError(
                    "An index with this name already exists, "
                    "but it has no content_vector field. "
                    "Do not overwrite it automatically."
                )

            if (
                vector_field.vector_search_dimensions
                != EXPECTED_DIMENSIONS
            ):
                raise RuntimeError(
                    "Existing index has an incorrect vector dimension."
                )

            print("Existing CloudForge index verified.")
            return existing

        except ResourceNotFoundError:
            index = self._build_index()

            created = self.client.create_index(index)

            print("CloudForge vector index created successfully.")

            return created

    def close(self):
        self.client.close()
