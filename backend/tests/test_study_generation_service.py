
import json

import pytest

from app.services.study_generation_service import (
    StudyGenerationService,
    StudyGenerationServiceError,
)


DOCUMENT_ID = "doc-test123"


@pytest.fixture
def sample_document():

    return {
        "document_id": DOCUMENT_ID,
        "filename": "sample.pdf",
        "file_type": "pdf",
        "chunks": [
            {
                "chunk_id": "chunk-1",
                "document_id": DOCUMENT_ID,
                "chunk_index": 0,
                "content": "Machine learning is a subset of artificial intelligence.",
                "source": {
                    "page_number": 1,
                    "location": "Page 1",
                },
            },
            {
                "chunk_id": "chunk-2",
                "document_id": DOCUMENT_ID,
                "chunk_index": 1,
                "content": "Supervised learning uses labeled training data.",
                "source": {
                    "page_number": 2,
                    "location": "Page 2",
                },
            },
        ],
    }


def create_test_service(monkeypatch, responses=None):
    """
    Create a service without initializing Azure OpenAI.

    All model responses are mocked, so these tests
    do not consume Azure OpenAI credits.
    """

    service = object.__new__(StudyGenerationService)

    service.deployment = "test-deployment"

    service.usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }

    if responses is not None:

        response_iterator = iter(responses)

        def fake_chat_json(
            system_prompt,
            user_prompt,
            max_tokens=1800,
        ):
            return next(response_iterator)

        monkeypatch.setattr(
            service,
            "_chat_json",
            fake_chat_json,
        )

    return service


def evidence_response():

    return {
        "facts": [
            {
                "fact": "Machine learning is a subset of artificial intelligence.",
                "source_ids": ["S1"],
            },
            {
                "fact": "Supervised learning uses labeled training data.",
                "source_ids": ["S2"],
            },
        ]
    }


def valid_mcq():

    return {
        "question": "What type of data does supervised learning use?",
        "options": {
            "A": "Unlabeled data",
            "B": "Labeled training data",
            "C": "Random data",
            "D": "No training data",
        },
        "correct_answer": "B",
        "explanation": "The document states that supervised learning uses labeled training data.",
        "source_ids": ["S2"],
    }


# --------------------------------------------------
# DOCUMENT VALIDATION
# --------------------------------------------------

def test_valid_document_passes_validation(sample_document):

    StudyGenerationService._validate_document(
        sample_document
    )


def test_rejects_document_without_chunks():

    document = {
        "document_id": DOCUMENT_ID,
        "chunks": [],
    }

    with pytest.raises(ValueError):
        StudyGenerationService._validate_document(document)


def test_rejects_invalid_chunk_content(sample_document):

    sample_document["chunks"][0]["content"] = ""

    with pytest.raises(ValueError):
        StudyGenerationService._validate_document(
            sample_document
        )


def test_rejects_mismatched_chunk_document_id(sample_document):

    sample_document["chunks"][0]["document_id"] = (
        "another-document"
    )

    with pytest.raises(ValueError):
        StudyGenerationService._validate_document(
            sample_document
        )


# --------------------------------------------------
# GENERATION COUNT VALIDATION
# --------------------------------------------------

@pytest.mark.parametrize(
    "count",
    [1, 5, 10, 30],
)
def test_valid_generation_counts(count):

    StudyGenerationService._validate_count(count)


@pytest.mark.parametrize(
    "count",
    [0, -1, 31, True, 2.5, "10", None],
)
def test_rejects_invalid_generation_counts(count):

    with pytest.raises(ValueError):
        StudyGenerationService._validate_count(count)


# --------------------------------------------------
# SOURCE PREPARATION
# --------------------------------------------------

def test_prepare_chunks_generates_source_ids(sample_document):

    records, source_map = (
        StudyGenerationService._prepare_chunks(
            sample_document
        )
    )

    assert len(records) == 2

    assert records[0]["source_id"] == "S1"
    assert records[1]["source_id"] == "S2"

    assert source_map["S1"]["chunk_id"] == "chunk-1"
    assert source_map["S2"]["chunk_id"] == "chunk-2"


def test_prepare_chunks_preserves_page_metadata(sample_document):

    _, source_map = (
        StudyGenerationService._prepare_chunks(
            sample_document
        )
    )

    assert source_map["S1"]["page_number"] == 1
    assert source_map["S2"]["page_number"] == 2

    assert source_map["S1"]["location"] == "Page 1"


# --------------------------------------------------
# BATCHING
# --------------------------------------------------

def test_make_batches_preserves_all_records():

    records = [
        {"source_id": "S1", "content": "First section."},
        {"source_id": "S2", "content": "Second section."},
        {"source_id": "S3", "content": "Third section."},
    ]

    batches = StudyGenerationService._make_batches(
        records,
        max_characters=1000,
    )

    flattened = [
        record
        for batch in batches
        for record in batch
    ]

    assert flattened == records


def test_make_batches_respects_serialized_character_limit():

    records = [
        {"source_id": "S1", "content": "First section."},
        {"source_id": "S2", "content": "Second section."},
    ]

    single_record_size = len(
        json.dumps(records[0], ensure_ascii=False)
    )

    batches = StudyGenerationService._make_batches(
        records,
        max_characters=single_record_size,
    )

    assert len(batches) == 2

    assert batches[0] == [records[0]]
    assert batches[1] == [records[1]]


def test_make_batches_handles_single_oversized_record():

    records = [
        {
            "source_id": "S1",
            "content": "A" * 100,
        }
    ]

    batches = StudyGenerationService._make_batches(
        records,
        max_characters=10,
    )

    # A single record is never silently discarded.
    assert len(batches) == 1
    assert batches[0] == records


# --------------------------------------------------
# EVIDENCE VALIDATION
# --------------------------------------------------

def test_normalize_facts_removes_invalid_source_ids():

    payload = {
        "facts": [
            {
                "fact": "Valid fact.",
                "source_ids": ["S1", "S99"],
            },
            {
                "fact": "Fact without valid sources.",
                "source_ids": ["S99"],
            },
        ]
    }

    result = StudyGenerationService._normalize_facts(
        payload,
        allowed_source_ids={"S1", "S2"},
    )

    assert len(result) == 1

    assert result[0]["fact"] == "Valid fact."
    assert result[0]["source_ids"] == ["S1"]


def test_normalize_facts_rejects_missing_source_ids():

    payload = {
        "facts": [
            {
                "fact": "Unsupported fact.",
                "source_ids": [],
            }
        ]
    }

    result = StudyGenerationService._normalize_facts(
        payload,
        allowed_source_ids={"S1"},
    )

    assert result == []


def test_valid_source_ids_filters_unknown_and_duplicates():

    result = StudyGenerationService._valid_source_ids(
        ["S1", "S2", "S1", "S99"],
        {"S1", "S2"},
    )

    assert result == ["S1", "S2"]


# --------------------------------------------------
# EVIDENCE PREPARATION
# --------------------------------------------------

def test_prepare_evidence_uses_mocked_model(
    monkeypatch,
    sample_document,
):

    service = create_test_service(
        monkeypatch,
        responses=[evidence_response()],
    )

    evidence, source_map = service._prepare_evidence(
        sample_document
    )

    assert len(evidence) == 2
    assert len(source_map) == 2

    assert evidence[0]["source_ids"] == ["S1"]
    assert evidence[1]["source_ids"] == ["S2"]


def test_prepare_evidence_rejects_empty_model_evidence(
    monkeypatch,
    sample_document,
):

    service = create_test_service(
        monkeypatch,
        responses=[
            {"facts": []},
        ],
    )

    with pytest.raises(StudyGenerationServiceError):
        service._prepare_evidence(sample_document)


# --------------------------------------------------
# SUMMARY GENERATION
# --------------------------------------------------

def test_generate_summary_returns_grounded_sections(
    monkeypatch,
    sample_document,
):

    summary_response = {
        "title": "Machine Learning Summary",

        "overview": {
            "text": "Machine learning is a subset of artificial intelligence.",
            "source_ids": ["S1", "S99"],
        },

        "sections": [
            {
                "heading": "Supervised Learning",
                "content": "Supervised learning uses labeled training data.",
                "source_ids": ["S2"],
            },
            {
                "heading": "Unsupported Section",
                "content": "Unsupported information.",
                "source_ids": ["S99"],
            },
        ],

        "key_points": [
            {
                "text": "Supervised learning uses labeled data.",
                "source_ids": ["S2"],
            }
        ],
    }

    service = create_test_service(
        monkeypatch,
        responses=[
            evidence_response(),
            summary_response,
        ],
    )

    result = service.generate_summary(
        document=sample_document,
        summary_length="standard",
    )

    assert result["status"] == "success"

    assert result["summary"]["title"] == (
        "Machine Learning Summary"
    )

    assert result["summary"]["overview"]["source_ids"] == [
        "S1"
    ]

    assert len(result["summary"]["sections"]) == 1

    assert len(result["summary"]["key_points"]) == 1

    used_sources = {
        source["source_id"]
        for source in result["sources"]
    }

    assert used_sources == {"S1", "S2"}


def test_generate_summary_rejects_missing_overview(
    monkeypatch,
    sample_document,
):

    service = create_test_service(
        monkeypatch,
        responses=[
            evidence_response(),
            {
                "title": "Invalid Summary",
                "sections": [],
            },
        ],
    )

    with pytest.raises(StudyGenerationServiceError):
        service.generate_summary(sample_document)


def test_generate_summary_rejects_invalid_length(
    monkeypatch,
    sample_document,
):

    service = create_test_service(
        monkeypatch,
        responses=[],
    )

    with pytest.raises(ValueError):
        service.generate_summary(
            sample_document,
            summary_length="very_long",
        )


# --------------------------------------------------
# FLASHCARD GENERATION
# --------------------------------------------------

def test_generate_flashcards_validates_sources_and_count(
    monkeypatch,
    sample_document,
):

    flashcard_response = {
        "flashcards": [
            {
                "question": "What is machine learning?",
                "answer": "A subset of artificial intelligence.",
                "source_ids": ["S1"],
            },
            {
                "question": "What does supervised learning use?",
                "answer": "Labeled training data.",
                "source_ids": ["S2"],
            },
            {
                "question": "Unsupported question?",
                "answer": "Unsupported answer.",
                "source_ids": ["S99"],
            },
        ]
    }

    service = create_test_service(
        monkeypatch,
        responses=[
            evidence_response(),
            flashcard_response,
        ],
    )

    result = service.generate_flashcards(
        document=sample_document,
        count=2,
    )

    assert result["status"] == "success"
    assert result["requested_count"] == 2
    assert result["generated_count"] == 2

    assert len(result["flashcards"]) == 2

    assert result["flashcards"][0]["id"] == 1
    assert result["flashcards"][1]["id"] == 2

    used_sources = {
        source["source_id"]
        for source in result["sources"]
    }

    assert used_sources == {"S1", "S2"}


def test_generate_flashcards_rejects_invalid_output(
    monkeypatch,
    sample_document,
):

    service = create_test_service(
        monkeypatch,
        responses=[
            evidence_response(),
            {"flashcards": []},
        ],
    )

    with pytest.raises(StudyGenerationServiceError):
        service.generate_flashcards(sample_document)


# --------------------------------------------------
# MCQ GENERATION
# --------------------------------------------------

def test_generate_mcqs_validates_four_options(
    monkeypatch,
    sample_document,
):

    valid_question = valid_mcq()

    invalid_question = {
        "question": "Invalid question?",
        "options": {
            "A": "Option A",
            "B": "Option B",
            "C": "Option C",
        },
        "correct_answer": "A",
        "explanation": "Invalid question has only three options.",
        "source_ids": ["S1"],
    }

    mcq_response = {
        "questions": [
            valid_question,
            invalid_question,
        ]
    }

    service = create_test_service(
        monkeypatch,
        responses=[
            evidence_response(),
            mcq_response,
        ],
    )

    result = service.generate_mcqs(
        document=sample_document,
        count=5,
    )

    assert result["status"] == "success"
    assert result["generated_count"] == 1

    question = result["questions"][0]

    assert set(question["options"]) == {
        "A", "B", "C", "D"
    }

    assert question["correct_answer"] == "B"

    assert question["source_ids"] == ["S2"]

    assert result["sources"][0]["source_id"] == "S2"


def test_generate_mcqs_rejects_questions_without_valid_sources(
    monkeypatch,
    sample_document,
):

    unsupported_question = valid_mcq()

    unsupported_question["source_ids"] = ["S99"]

    service = create_test_service(
        monkeypatch,
        responses=[
            evidence_response(),
            {
                "questions": [unsupported_question]
            },
        ],
    )

    with pytest.raises(StudyGenerationServiceError):
        service.generate_mcqs(sample_document)


def test_generate_mcqs_rejects_invalid_count(
    monkeypatch,
    sample_document,
):

    service = create_test_service(
        monkeypatch,
        responses=[],
    )

    with pytest.raises(ValueError):
        service.generate_mcqs(
            document=sample_document,
            count=50,
        )
