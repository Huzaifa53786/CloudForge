
import pytest

from app.services.document_content_service import (
    DocumentContentService,
    DocumentContentServiceError,
)


DOCUMENT_ID = "doc-test123"


class FakeBlobStorage:

    def __init__(self, extracted_data):
        self.extracted_data = extracted_data
        self.closed = False

    def download_extracted_content(self, document_id):
        return self.extracted_data

    def close(self):
        self.closed = True


@pytest.fixture
def sample_document():

    return {
        "document_id": DOCUMENT_ID,
        "filename": "sample.pdf",
        "file_type": "pdf",
        "chunks": [
            {
                "chunk_id": "chunk-2",
                "document_id": DOCUMENT_ID,
                "chunk_index": 1,
                "content": "Second document section.",
                "page_number": 2,
                "location": "Page 2",
            },
            {
                "chunk_id": "chunk-1",
                "document_id": DOCUMENT_ID,
                "chunk_index": 0,
                "content": "First document section.",
                "page_number": 1,
                "location": "Page 1",
            },
        ],
    }


def test_loads_all_chunks_in_original_order(sample_document):

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    result = service.load_document(DOCUMENT_ID)

    assert result["status"] == "loaded"
    assert result["chunk_count"] == 2
    assert result["filename"] == "sample.pdf"

    assert [
        chunk["chunk_index"]
        for chunk in result["chunks"]
    ] == [0, 1]

    assert result["chunks"][0]["content"] == (
        "First document section."
    )


def test_preserves_source_metadata(sample_document):

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    result = service.load_document(DOCUMENT_ID)

    first_chunk = result["chunks"][0]

    assert first_chunk["source"]["page_number"] == 1
    assert first_chunk["source"]["location"] == "Page 1"


def test_calculates_character_count(sample_document):

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    result = service.load_document(DOCUMENT_ID)

    expected = sum(
        len(chunk["content"])
        for chunk in sample_document["chunks"]
    )

    assert result["character_count"] == expected


def test_rejects_invalid_document_id(sample_document):

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    with pytest.raises(ValueError):
        service.load_document("../invalid")


def test_rejects_document_id_mismatch(sample_document):

    sample_document["document_id"] = "another-document"

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    with pytest.raises(DocumentContentServiceError):
        service.load_document(DOCUMENT_ID)


def test_rejects_empty_chunks():

    storage = FakeBlobStorage({
        "document_id": DOCUMENT_ID,
        "chunks": [],
    })

    service = DocumentContentService(storage=storage)

    with pytest.raises(DocumentContentServiceError):
        service.load_document(DOCUMENT_ID)


def test_rejects_duplicate_chunk_indices(sample_document):

    sample_document["chunks"][1]["chunk_index"] = 1

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    with pytest.raises(DocumentContentServiceError):
        service.load_document(DOCUMENT_ID)


def test_rejects_invalid_chunk_content(sample_document):

    sample_document["chunks"][0]["content"] = ""

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    with pytest.raises(DocumentContentServiceError):
        service.load_document(DOCUMENT_ID)


def test_closes_only_owned_storage(sample_document):

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    service.close()

    assert storage.closed is False


def test_load_document_supports_actual_ingestion_text_schema(
    sample_document,
):
    """
    The ingestion pipeline stores chunk text under 'text',
    not 'content'. Verify that the service normalizes it.
    """

    for chunk in sample_document["chunks"]:
        chunk["text"] = chunk.pop("content")

    storage = FakeBlobStorage(sample_document)

    service = DocumentContentService(storage=storage)

    result = service.load_document(DOCUMENT_ID)

    assert result["status"] == "loaded"
    assert result["chunk_count"] == 2

    assert result["chunks"][0]["content"] == (
        "First document section."
    )

    assert result["chunks"][1]["content"] == (
        "Second document section."
    )
